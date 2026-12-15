"""Measure reference sensitivity on complete v1 captures, without ranking-based selection."""

import argparse
import json
from pathlib import Path

from audit import legacy
from fixtures import TOKENIZER, V1, inputs, sha


def validate(root):
    base = json.loads((root / "canonical/manifest.json").read_text())
    if (
        base["settings"]["batch"] != 1
        or base["settings"]["chunk"] != 0
        or base["settings"]["attention"] != "eager"
        or base["settings"]["limit"]
        or base["settings"]["v2"]
        or base["fixture"] != sha(V1)
        or base["tokenizer"] != sha(TOKENIZER)
        or base["checkpoint"]
        != json.loads(Path(__file__).with_name("checkpoint.json").read_text())
    ):
        raise ValueError("unexpected canonical configuration")
    expected = [(r["w"], r["p"], r["off"]) for r in inputs(V1)]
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
            path = root / label
            m = json.loads((path / "manifest.json").read_text())
            if (
                m["status"] != "complete"
                or m["attention"] != m["settings"]["attention"]
                or m["positions"] != 1180
                or m["settings"] != base["settings"] | change
                or m["raw"] != sha(path / "raw.jsonl")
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
                        "kv_dtype",
                        "threads",
                        "state_dtype",
                        "experts",
                        "seed",
                        "use_cache",
                        "log_softmax",
                        "rocm",
                        "cuda",
                        "model_class",
                        "python",
                    )
                )
            ):
                raise ValueError(f"{label}: capture mismatch")
            with (path / "raw.jsonl").open() as stream:
                keys = [(r["w"], r["p"], r["off"]) for r in map(json.loads, stream)]
            if keys != expected:
                raise ValueError(f"{label}: wrong positions or order")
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
