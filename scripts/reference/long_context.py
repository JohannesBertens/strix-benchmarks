"""Paired continuation diagnostics by context length. Keep separate from v2 rankings."""

import argparse
import hashlib
import json
from pathlib import Path

from fixtures import sha
from score import capture_digest, read, score

DEPTHS = (4096, 32768, 131072)
COUNT = 128


def build():
    pins = {
        name: digest
        for digest, name in (
            line.split() for line in Path("data/SHA256SUMS").read_text().splitlines()
        )
    }

    def body(name):
        path = Path(f"data/speed/{name}.ids")
        if sha(path) != pins[str(path)]:
            raise ValueError(f"input mismatch: {path}")
        ids = list(map(int, path.read_text().split(",")))[3:-7]
        if min(ids) < 0 or max(ids) >= 248044:
            raise ValueError("unexpected special token")
        return ids

    pools = {"prose": body("prose_32k") + body("prose_128k"), "code": body("code_128k")}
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
    docs, digest = build()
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
