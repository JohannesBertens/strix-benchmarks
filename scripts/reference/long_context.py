"""Paired continuation diagnostics by context length. Keep separate from v2 rankings."""

import argparse
import hashlib
import json
from pathlib import Path

from fixtures import V2, inputs, sha
from score import capture_digest, capture_stream, read, score

DEPTHS = (4096, 32768, 131072)
COUNT = 128


PILOT = "e12626e78d2dca42ed1debdd64e41a7de8407f2871da07c386a88af402620a92"


def build(*, pilot=False):
    pins = {
        name: digest
        for digest, name in (
            line.split() for line in Path("data/SHA256SUMS").read_text().splitlines()
        )
    }

    def load(path):
        if sha(path) != pins[str(path)]:
            raise ValueError(f"input mismatch: {path}")
        return list(map(int, path.read_text().split(",")))

    def body(name):
        ids = load(Path(f"data/speed/{name}.ids"))[3:-7]
        if min(ids) < 0 or max(ids) >= 248044:
            raise ValueError("unexpected special token")
        if pilot:
            return ids
        # The speed fixtures end with a shared blank line and "Task:".
        cuts = [i for i in range(len(ids) - 2) if ids[i : i + 3] == [987, 6065, 25]]
        if len(cuts) != 1:
            raise ValueError(f"{name}: ambiguous speed task boundary")
        return ids[: cuts[0]] + [987]

    pools = {"prose": body("prose_32k") + body("prose_128k"), "code": body("code_128k")}
    if not pilot:
        pools["prose"].extend(inputs(V2)[0]["ids"])
        pools["code"].extend(load(Path("data/long/code.ids")))
        for kind, pool in pools.items():
            # Reject an exact 32-ID target span anywhere in the prefix.
            held = pool[-COUNT:]
            prefix = pool[-COUNT - max(DEPTHS) : -COUNT]
            spans = {tuple(held[i : i + 32]) for i in range(COUNT - 31)}
            if any(tuple(prefix[i : i + 32]) in spans for i in range(len(prefix) - 31)):
                raise ValueError(f"{kind}: repeated target span")
    docs = []
    for depth in DEPTHS:
        for kind, pool in pools.items():
            ids = pool[-depth - COUNT :]
            if len(ids) != depth + COUNT:
                raise ValueError("insufficient context")
            docs.append(
                {
                    "w": len(docs),
                    "kind": kind,
                    "ids": ids,
                    "positions": list(range(depth, depth + COUNT)),
                }
            )
    digest = hashlib.sha256(
        json.dumps(docs, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return docs, digest


def compare(teacher, student):
    with capture_stream(teacher) as stream:
        pilot = json.loads(next(stream))["fixture"] == PILOT
    docs, digest = build(pilot=pilot)
    t = read(teacher, docs, True, fixture=digest)
    s = read(student, docs, fixture=digest)
    rows = []
    for doc in docs:
        subset = {(doc["w"], p): t[doc["w"], p] for p in doc["positions"]}
        metrics = score(subset, {key: s[key] for key in subset})
        for key in ("per_window", "ci95", "windows"):
            metrics.pop(key)
        rows.append(dict(kind=doc["kind"], prefix=doc["positions"][0], **metrics))
    return {
        "teacher": capture_digest(teacher),
        "student": capture_digest(student),
        "fixture": digest,
        "results": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("teacher", type=Path)
    parser.add_argument("student", type=Path)
    a = parser.parse_args()
    print(json.dumps(compare(a.teacher, a.student), indent=2))
