"""Measure repeatability on one frozen teacher partition. Inputs must use identical settings."""

import argparse
import json
import math
from itertools import combinations
from pathlib import Path
from statistics import mean

from fixtures import V2, inputs, sha
from score import capture_digest, normalized, read, score, summarize

TEACHER = Path("data/bf16-v2/teacher.jsonl.gz")


def pair(first, second, teacher):
    """Average both KL directions without treating a student's ID order as a ranking."""
    by_window = {}
    flips = confident = 0
    for key, t in teacher.items():
        a, b = first[key], second[key]
        if a["ids"] != t["ids"] or b["ids"] != t["ids"]:
            raise ValueError("teacher-selected IDs differ")
        p, q = normalized(a), normalized(b)
        value = (
            math.fsum(
                (math.exp(x) - math.exp(y)) * (x - y) for x, y in zip(p, q, strict=True)
            )
            / 2
        )
        by_window.setdefault(key[0], []).append(value)
        if a["top1"] != b["top1"]:
            flips += 1
            confident += t["lp"][0] - t["lp"][1] >= 2
    return {
        **summarize({w: mean(vals) for w, vals in by_window.items()}),
        "top1": 1 - flips / len(teacher),
        "changed_top1": flips,
        "changed_on_confident_teacher": confident,
    }


def repeat(paths):
    if len(paths) < 2 or len({p.resolve() for p in paths}) != len(paths):
        raise ValueError("provide at least two distinct captures")
    docs = inputs(V2)
    teacher = read(TEACHER, docs, True)
    runs = [read(p, docs) for p in paths]
    scores = [score(teacher, run) for run in runs]
    pairs = {
        f"{i + 1}-{j + 1}": pair(runs[i], runs[j], teacher)
        for i, j in combinations(range(len(runs)), 2)
    }
    windows = {
        w: mean(s["per_window"][w] for s in scores) for w in scores[0]["per_window"]
    }
    return {
        "metric": "v2 teacher KL and mean bidirectional repeat KL on the teacher partition, nats",
        "teacher": capture_digest(TEACHER),
        "fixture": sha(V2),
        "positions": len(teacher),
        "teacher_kl": summarize(windows),
        "teacher_kl_range": [
            min(s["mean"] for s in scores),
            max(s["mean"] for s in scores),
        ],
        "runs": [
            {"sha256": capture_digest(p), **s}
            for p, s in zip(paths, scores, strict=True)
        ],
        "pairs": pairs,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+")
    print(json.dumps(repeat(parser.parse_args().paths), indent=2))
