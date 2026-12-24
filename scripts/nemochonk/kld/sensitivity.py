"""Recompute full KL against both alternate teacher captures, paired by window."""

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from pathlib import Path

import numpy as np
from score import DIGEST, digest, normalize, rows, windows


def evaluate(teachers, students, start):
    block = slice(start, start + 16)
    q = [normalize(y[block]) for y in students]
    values = []
    for x in teachers:
        p = normalize(x[block])
        mass = np.exp(p)
        values.append([(mass * (p - y)).sum(axis=1).mean() for y in q])
    return np.array(values)


def paired(values, profiles):
    samples = np.random.default_rng(0).integers(20, size=(10000, 20))
    differences = []
    for i, j in combinations(range(len(profiles)), 2):
        delta = values[:, i] - values[:, j]
        differences.append(
            {
                "left": profiles[i],
                "right": profiles[j],
                "mean": float(delta.mean()),
                "ci95": np.quantile(
                    delta[samples].mean(axis=1), [0.025, 0.975]
                ).tolist(),
            }
        )
    return {
        "means": dict(zip(profiles, values.mean(axis=0).tolist())),
        "differences": differences,
        "windows": values.tolist(),
    }


def main(out, paths):
    profiles = [path.parent.name for path in paths]
    if sorted(profiles) not in (
        ["ciru-crown", "ciru-masterclass", "loom-q4"],
        ["faf", "loom-q4", "loom-q8"],
        ["crucible", "faf", "gufo", "libosmos", "loom-q4", "loom-q8"],
    ):
        raise ValueError(profiles)
    scores = []
    for path in paths:
        run = json.loads((path / "run.json").read_text())
        result = json.loads((path / "kld/scores.json").read_text())
        if (
            run["phases"] != {"kld": "complete"}
            or run["profile"] != path.parent.name
            or result["fixture_sha256"] != DIGEST
        ):
            raise ValueError(path)
        scores.append([x["full_kl"] for x in result["windows"]])
    captures = []
    for path in paths:
        raw = path / "kld/rows"
        if not raw.exists() and os.getenv("NANO_KLD_SCRATCH"):
            raw = (
                Path(os.environ["NANO_KLD_SCRATCH"])
                / path.parent.name
                / path.name
                / "rows"
            )
        expected = json.loads((path / "kld/provenance.json").read_text())["windows"]
        if [digest(raw / f"{w}.bin") for w in range(20)] != expected:
            raise ValueError(f"capture digest mismatch: {path}")
        captures.append(raw)
    controls = ["chunk", "batch"]
    ref = Path(".cache/nano-kld/ref")
    values = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for record in windows():
            w = record["w"]
            teachers = [rows(ref / label, w) for label in controls]
            students = [rows(path, w) for path in captures]
            jobs = [
                pool.submit(evaluate, teachers, students, i) for i in range(0, 512, 16)
            ]
            values.append(np.mean([job.result() for job in jobs], axis=0))
            print(w, values[-1], flush=True)
    data = {
        "runs": {p.parent.name: p.name for p in paths},
        "teacher": paired(np.array(scores).T, profiles),
    }
    for i, label in enumerate(controls):
        data[label] = paired(np.array(values)[:, i, :], profiles)
    with out.open("x") as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]), list(map(Path, sys.argv[2:])))
