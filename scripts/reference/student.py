"""Managed v2 capture. The common runner passes its open benchmark lock."""

import fcntl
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
from reference.verify import verify
from common.benchmark import unoccupied, write

TEACHER = Path("data/bf16-v2/teacher.jsonl.gz")


def prefix_rows(engine, work, docs, dest):
    """Loom and Crucible expose one distribution per independent prefix."""
    teacher = read(TEACHER, docs, True)
    fixture = sha(V2)
    index = 0
    with dest.open("x", buffering=1) as stream:
        for doc in docs:
            for pos in doc["positions"]:
                path = work / "rows" / f"{index}.bin"
                size = path.stat().st_size
                header = 32 if engine == "loom" else 0
                width = (size - header) // 4
                if width not in (248077, VOCAB) or size != header + 4 * width:
                    raise ValueError(f"{path}: unexpected logit width")
                if header:
                    with path.open("rb") as f:
                        if f.read(header) != struct.pack(
                            "<8sII16x", b"mbuflgt1", width, 1
                        ):
                            raise ValueError(f"{path}: invalid Loom header")
                logits = torch.from_file(str(path), size=size // 4)[header // 4 :]
                t = teacher[doc["w"], pos]
                if max(*t["ids"], doc["ids"][pos]) >= width:
                    raise ValueError(f"{path}: teacher ID outside vocabulary")
                # Some engines omit the unused padding at the end of the vocabulary.
                lp = logits.double().log_softmax(0)
                lp = torch.nn.functional.pad(lp, (0, VOCAB - width), value=-torch.inf)
                row = project(doc, pos, lp, fixture, t)
                print(json.dumps(row, allow_nan=False), file=stream)
                index += 1


def main(engine, out, lock):
    if not os.path.samestat(os.fstat(lock), Path("results/.lock").stat()):
        raise ValueError("expected the benchmark lock")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    unoccupied()
    verify()
    docs = inputs(V2)
    work = out / "work"
    raw = out / "raw.jsonl"
    if engine != "halogen":
        work.mkdir()
        # Load the engine-specific exporter only for this run.
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "exporter", Path("scripts") / engine / "v2.py"
        )
        exporter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(exporter)
        exporter.dump(work, docs)
    if engine in ("loom", "crucible"):
        prefix_rows(engine, work, docs, raw)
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
            engine: dict(
                expected=10240,
                observed=n,
                usable=n,
                matched=n,
                reference=10240,
                errors=0,
            )
        },
    )
    write(out / "scores.json", result)
    summary = f"v2 {engine} KL {score['mean']:.6f}, top-1 {score['top1']:.2%}, {n} positions over {score['windows']} windows"
    (out / "scores.txt").write_text(summary + "\n")
    print(summary)


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]))
