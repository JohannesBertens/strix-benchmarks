"""Managed v2 capture. The common runner passes its open benchmark lock."""

import fcntl
import importlib.util
import json
import os
import struct
import sys
from pathlib import Path
from types import SimpleNamespace

import torch
from fixtures import V2, inputs, sha
from native import capture
from score import VOCAB, compare, read
from selected import project

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.benchmark import V2_ENGINES, unoccupied, write
from reference.verify import verify

TEACHER = Path("data/bf16-v2/teacher.jsonl.gz")


def prefix_logits(path, loom):
    """Read the exact model vocabulary. Loom may omit unused padding IDs."""
    size = path.stat().st_size
    header = 32 if loom else 0
    width = (size - header) // 4
    if width not in (248077, VOCAB) or size != header + 4 * width:
        raise ValueError(f"{path}: unexpected logit width")
    if loom:
        with path.open("rb") as f:
            if f.read(header) != struct.pack("<8sII16x", b"mbuflgt1", width, 1):
                raise ValueError(f"{path}: invalid Loom header")
    return torch.from_file(str(path), size=size // 4, dtype=torch.float32)[
        header // 4 :
    ]


def prefix_rows(engine, work, docs, dest, teacher):
    """Loom and Crucible expose one distribution per independent prefix."""
    fixture = sha(V2)
    index = 0
    with dest.open("x", buffering=1) as stream:
        for doc in docs:
            for pos in doc["positions"]:
                path = work / "rows" / f"{index}.bin"
                logits = prefix_logits(path, engine == "loom")
                t = teacher[doc["w"], pos]
                if max(*t["ids"], doc["ids"][pos]) >= len(logits):
                    raise ValueError(f"{path}: teacher ID outside vocabulary")
                lp = logits.double().log_softmax(0)
                lp = torch.nn.functional.pad(
                    lp, (0, VOCAB - len(logits)), value=-torch.inf
                )
                row = project(doc, pos, lp, fixture, t)
                print(json.dumps(row, allow_nan=False), file=stream)
                index += 1


def exporter_for(engine):
    if engine not in V2_ENGINES or engine == "halogen":
        raise ValueError(f"no external exporter for {engine}")
    adapter = "llama.cpp" if engine in ("hon6", "gfx1151", "strix-llama") else engine
    spec = importlib.util.spec_from_file_location(
        "exporter", Path("scripts") / adapter / "v2.py"
    )
    exporter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exporter)
    return exporter


def main(engine, out, lock):
    if not os.path.samestat(os.fstat(lock), Path("results/.lock").stat()):
        raise ValueError("expected the benchmark lock")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    unoccupied()
    verify()
    docs = inputs(V2)
    expected = sum(len(doc["positions"]) for doc in docs)
    write(
        out / "coverage.json", {engine: {"expected": expected, "status": "incomplete"}}
    )
    work = out / "work"
    raw = out / "raw.jsonl"
    if engine != "halogen":
        work.mkdir()
        exporter = exporter_for(engine)
        if engine in ("hon6", "gfx1151", "strix-llama"):
            exporter.dump(work, docs, engine)
        else:
            exporter.dump(work, docs)
    if engine in ("loom", "crucible"):
        prefix_rows(engine, work, docs, raw, read(TEACHER, docs, True))
    else:
        capture(
            SimpleNamespace(
                teacher=TEACHER,
                out=out / "projected",
                halogen=engine == "halogen",
                reproject=None,
                dumps=work,
                chunk=1024,
            ),
            lock_fd=lock,
        )
        os.link(out / "projected/raw.jsonl", raw)
        if engine == "libstrix":
            exporter.validate(work, read(raw, docs))
    result = compare(TEACHER, [f"{engine}={raw}"])
    score = result["scores"][engine]
    n = score["positions"]
    write(
        out / "coverage.json",
        {
            engine: {
                "expected": expected,
                "observed": n,
                "usable": n,
                "matched": n,
                "reference": expected,
                "errors": 0,
            }
        },
    )
    result["capture"] = {
        "engine": engine,
        "method": "independent prefixes"
        if engine in ("loom", "crucible")
        else "causal windows",
        "model": "target",
        "mode": os.environ["MODE"] if engine in ("loom", "libstrix") else "ar",
        "student_sha256": sha(raw),
    }
    write(out / "scores.json", result)
    summary = f"v2 {engine} KL {score['mean']:.6f}, top-1 {score['top1']:.2%}, {n} positions over {score['windows']} windows"
    (out / "scores.txt").write_text(summary + "\n")
    print(summary)


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]))
