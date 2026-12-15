"""Measure reference sensitivity on complete v1 captures, without ranking-based selection."""

import argparse
import json
from pathlib import Path

from audit import legacy


def validate(root):
    base = json.loads((root / "canonical/manifest.json").read_text())
    refs = legacy.load_rows(legacy.TEACHER_DEFAULT)[1]
    result = {}
    for label, change in [
        ("canonical", {}),
        ("repeat", {}),
        ("batch", {"batch": 2}),
        ("chunk", {"chunk": 128}),
        ("sdpa", {"attention": "sdpa"}),
        ("llama.cpp", None),
    ]:
        if change is None:
            rows = refs
        else:
            from hashlib import sha256

            path = root / label
            m = json.loads((path / "manifest.json").read_text())
            if (
                m["status"] != "complete"
                or m["positions"] != 1180
                or m["settings"] != base["settings"] | change
                or m["raw"] != sha256((path / "raw.jsonl").read_bytes()).hexdigest()
                or any(
                    m[k] != base[k]
                    for k in (
                        "checkpoint",
                        "fixture",
                        "tokenizer",
                        "generator",
                        "hardware",
                        "torch",
                        "transformers",
                        "dtype",
                    )
                )
            ):
                raise ValueError(f"{label}: capture mismatch")
            rows = legacy.load_rows(path / "raw.jsonl", refs)[1]
        if rows.keys() != refs.keys():
            raise ValueError(f"{label}: incomplete v1 overlap")
        if label == "canonical":
            canonical = rows
            continue
        s = legacy.score_student(canonical, rows)
        stats = {
            k: s[k]
            for k in (
                "positions",
                "windows",
                "mean",
                "median",
                "p95",
                "p99",
                "max",
                "top1",
                "decided_flips",
                "decided_total",
                "ci95",
            )
        }
        if change is not None:
            kl, agreement = (0.0001, 0.999) if label == "repeat" else (0.005, 0.98)
            stats["within_target"] = 0 <= s["mean"] <= kl and s["top1"] >= agreement
        result[label] = stats
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    print(json.dumps(validate(p.parse_args().root), indent=2))
