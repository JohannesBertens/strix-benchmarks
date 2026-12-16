"""Score complete v2 captures on the teacher's 200 IDs and their complement."""

import argparse
import gzip
import hashlib
import json
import math
import random
from pathlib import Path
from statistics import mean

from fixtures import V2, inputs, sha

K = 200
VOCAB = 248320


def normalized(row, teacher=False):
    ids = row["ids"]
    lp = row["lp"]
    if (
        len(ids) != K
        or len(set(ids)) != K
        or len(lp) != K + 1
        or any(type(i) != int or not 0 <= i < VOCAB for i in [*ids, row["top1"]])
        or any(not math.isfinite(v) or v > 0 for v in [*lp, row["target_lp"]])
    ):
        raise ValueError("invalid selected probabilities")
    if teacher and (row["top1"] != ids[0] or lp[:-1] != sorted(lp[:-1], reverse=True)):
        raise ValueError("expected ordered teacher top IDs")
    if row["top1"] in ids and lp[ids.index(row["top1"])] != max(lp[:-1]):
        raise ValueError("inconsistent argmax")
    if row["target"] in ids and lp[ids.index(row["target"])] != row["target_lp"]:
        raise ValueError("inconsistent target")
    z = math.fsum(math.exp(v) for v in lp)
    if abs(z - 1) > 1e-5:
        raise ValueError("invalid probability mass")
    return [v - math.log(z) for v in lp]


def kl(t, s):
    if t["ids"] != s["ids"]:
        raise ValueError("teacher-selected IDs differ")
    p, q = normalized(t, True), normalized(s)
    return max(0.0, math.fsum(math.exp(a) * (a - b) for a, b in zip(p, q, strict=True)))


def capture_stream(path):
    return gzip.open(path, "rb") if path.suffix == ".gz" else path.open("rb")


def capture_digest(path):
    with capture_stream(path) as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path, docs, teacher=False, *, fixture=None):
    expected = {(d["w"], p): d["ids"][p] for d in docs for p in d["positions"]}
    fixture = fixture or sha(V2)
    rows = {}
    with capture_stream(path) as stream:
        for line in stream:
            r = json.loads(line)
            key = r["w"], r["position"]
            if (
                key in rows
                or key not in expected
                or r["target"] != expected[key]
                or r["fixture"] != fixture
            ):
                raise ValueError(
                    f"{path}: duplicate, mismatched or unexpected row {key}"
                )
            normalized(r, teacher)
            rows[key] = r
    if len(rows) != len(expected):
        raise ValueError(f"{path}: incomplete coverage {len(rows)}/{len(expected)}")
    return rows


def summarize(windows):
    means = [windows[w] for w in sorted(windows)]
    rng = random.Random(0)
    boot = sorted(
        sum(rng.choices(means, k=len(means))) / len(means) for _ in range(10000)
    )
    return {"mean": mean(means), "ci95": [boot[249], boot[9749]]}


def score(teacher, student):
    per_window = {}
    agree = decided = flips = 0
    values = []
    for key, t in teacher.items():
        s = student[key]
        value = kl(t, s)
        values.append(value)
        per_window.setdefault(key[0], []).append(value)
        same = t["top1"] == s["top1"]
        agree += same
        if t["lp"][0] - t["lp"][1] >= 2:
            decided += 1
            flips += not same
    windows = {w: mean(vals) for w, vals in per_window.items()}
    values.sort()
    n = len(values)
    return dict(
        **summarize(windows),
        positions=n,
        windows=len(windows),
        per_window=windows,
        top1=agree / n,
        decided_total=decided,
        decided_flips=flips,
        nll=-mean(r["target_lp"] for r in student.values()),
        median=(values[(n - 1) // 2] + values[n // 2]) / 2,
        p95=values[math.ceil(0.95 * n) - 1],
        p99=values[math.ceil(0.99 * n) - 1],
        maximum=values[-1],
    )


def compare(teacher, students):
    docs = inputs(V2)
    t = read(teacher, docs, True)
    scores = {}
    for spec in students:
        label, filename = spec.split("=", 1)
        if not label or label in scores:
            raise ValueError("expected unique student labels")
        scores[label] = score(t, read(Path(filename), docs))
    paired = {}
    for i, (name, s) in enumerate(scores.items()):
        for other in list(scores)[:i]:
            paired[f"{name} minus {other}"] = summarize(
                {
                    w: v - scores[other]["per_window"][w]
                    for w, v in s["per_window"].items()
                }
            )
    return {
        "metric": "v2 KL(teacher || student), 200 IDs + tail, nats",
        "fixture": sha(V2),
        "teacher": capture_digest(teacher),
        "scores": scores,
        "paired": paired,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("teacher", type=Path)
    p.add_argument("students", nargs="+", metavar="name=raw.jsonl")
    a = p.parse_args()
    print(json.dumps(compare(a.teacher, a.students), indent=2))
