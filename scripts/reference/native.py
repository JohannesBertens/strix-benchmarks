"""Gather selected-ID distributions from causal F32 logits, including Halogen ppl."""

import argparse
import fcntl
import json
import struct
import sys
from contextlib import closing, nullcontext
from pathlib import Path
from types import SimpleNamespace

import torch
from fixtures import TOKENIZER, V1, V2, inputs, sha
from score import VOCAB, capture_digest, read
from selected import project

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.benchmark import unoccupied
from halogen import offline


def project_dump(path, doc, teacher, fixture, first):
    n = len(doc["ids"]) - 1 - first
    if path.stat().st_size != 4 * VOCAB * n or sys.byteorder != "little":
        raise ValueError(f"{path}: expected {n} little-endian F32 rows")
    logits = torch.from_file(str(path), size=n * VOCAB, dtype=torch.float32).view(
        n, VOCAB
    )
    for pos in doc["positions"]:
        lp = logits[pos - 1 - first].double().log_softmax(0)
        yield project(doc, pos, lp, fixture, teacher[doc["w"], pos])


def halogen(out):
    work = out.resolve() / "work"
    return offline.Driver(
        SimpleNamespace(
            out_dir=work,
            work=work,
            run_json=work / "run.json",
            manifest=work / "manifest.tsv",
            tool_log=work / "tool.log",
            tokenizer=TOKENIZER,
            corpus=V1,
            stand_in=None,
            timeout=2400,
        )
    )


def capture(a, lock_fd=None):
    if getattr(a, "long", False):
        from long_context import build

        docs, fixture = build()
    else:
        docs, fixture = inputs(V2), sha(V2)
    teacher = read(a.teacher, docs, True, fixture=fixture)
    a.out.mkdir(parents=True, exist_ok=False)
    raw = a.out / "raw.jsonl"
    meta = {
        "fixture": fixture,
        "teacher": capture_digest(a.teacher),
        "engine": "halogen" if a.halogen or a.reproject else "external",
        "log_softmax": "float64",
        "status": "started",
        "windows": [],
    }

    def save():
        (a.out / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")

    save()
    with raw.open("x", buffering=1) as stream:

        def collect(doc, path, first):
            for row in project_dump(path, doc, teacher, fixture, first):
                print(json.dumps(row, allow_nan=False), file=stream)
            meta["windows"].append(
                {"w": doc["w"], "sha256": sha(path), "first_logit": first}
            )
            save()

        if a.reproject:
            source = a.reproject / "manifest.json"
            original = json.loads(source.read_text())
            if (
                original["engine"] != "halogen"
                or original["fixture"] != fixture
                or len(original["windows"]) != len(docs)
            ):
                raise ValueError("expected a full Halogen dump of the same fixture")
            meta.update(
                image=original["image"],
                chunk=original["chunk"],
                source_manifest=sha(source),
            )
            for doc, info in zip(docs, original["windows"], strict=True):
                tag = f"window-{doc['w']}"
                work = a.reproject / "work"
                path = work / "runs" / tag / "ROWS.bin"
                ids = (work / "in" / f"{tag}.ids.bin").read_bytes()
                if (
                    ids != struct.pack(f"<{len(doc['ids'])}i", *doc["ids"])
                    or info["w"] != doc["w"]
                    or info["first_logit"] != doc["positions"][0] - 1
                    or sha(path) != info["sha256"]
                ):
                    raise ValueError(f"{tag}: original dump or ID mismatch")
                collect(doc, path, info["first_logit"])
        elif a.halogen:
            with (
                (
                    Path("results/.lock").open("a")
                    if lock_fd is None
                    else nullcontext(lock_fd)
                ) as lock,
                closing(halogen(a.out)) as driver,
            ):
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                unoccupied()
                driver.prepare()
                meta.update(image=driver.state["image"], chunk=a.chunk)
                save()
                for doc in docs:
                    tag = f"window-{doc['w']}"
                    first = doc["positions"][0] - 1
                    rc, *_ = driver.ppl(
                        tag, doc["ids"], a.chunk, first, len(doc["ids"]) - 1
                    )
                    if rc:
                        raise RuntimeError(
                            f"{tag}: Halogen exited {rc}, see work/tool.log"
                        )
                    collect(doc, driver.work / "runs" / tag / "ROWS.bin", first)
        else:
            for doc in docs:
                prefix = a.dumps / f"window-{doc['w']}"
                if (
                    json.loads(prefix.with_suffix(".ids.json").read_text())
                    != doc["ids"]
                ):
                    raise ValueError(f"{prefix}: input mismatch")
                collect(
                    doc,
                    prefix.with_suffix(".bin"),
                    doc["positions"][0] - 1 if getattr(a, "long", False) else 0,
                )
    read(raw, docs, fixture=fixture)
    meta.update(
        status="complete",
        positions=sum(len(doc["positions"]) for doc in docs),
        raw=sha(raw),
    )
    save()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("teacher", type=Path)
    p.add_argument("out", type=Path)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--halogen", action="store_true")
    source.add_argument("--dumps", type=Path)
    source.add_argument(
        "--reproject", type=Path, help="verify and reuse saved Halogen rows"
    )
    p.add_argument("--chunk", type=int, choices=[8, 1024], default=1024)
    p.add_argument(
        "--long",
        action="store_true",
        help="paired contexts, external dumps contain only final 128 predictions",
    )
    capture(p.parse_args())
