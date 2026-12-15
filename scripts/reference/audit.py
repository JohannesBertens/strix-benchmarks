"""Reproduce the v1 boundary audit and compare fixed AR controls to a replacement teacher."""

import argparse
import json
import statistics
import sys
from pathlib import Path

from tokenizers import Tokenizer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import score_kld as legacy

RUNS = {
    "fp8": "libstrix/20261214T160452.578559Z",
    "int4": "libstrix/20261214T153348.238801Z",
    "q4": "gufo/20261214T012157.594746Z",
    "q8": "gufo/20261214T014238.809762Z",
}


def audit(teacher, repeat):
    tok = Tokenizer.from_file("data/tokenizer.json")
    lengths = {}
    groups = {}
    with open("data/quality.jsonl") as stream:
        for r in map(json.loads, stream):
            ids = tok.encode(r["prompt"] + r["actual"], add_special_tokens=False).ids
            lengths[r["w"], r["p"], r["off"]] = len(r["ids"])
            groups[r["w"], r["p"], r["off"]] = ids[: len(r["ids"])] != r["ids"]
    keys = set(legacy.load_rows(legacy.TEACHER_DEFAULT)[1])

    def matched(path):
        seen = set()
        with Path(path).open() as stream:
            for r in map(json.loads, stream):
                key = r["w"], r["p"], r["off"]
                if key in seen or key not in lengths:
                    raise ValueError(f"{path}: unexpected or repeated {key}")
                seen.add(key)
                if "usage" in r and r["usage"]["prompt_tokens"] != lengths[key]:
                    raise ValueError(f"{path}: prompt length mismatch {key}")
        rows = legacy.load_rows(path, keys)[1]
        if rows.keys() != keys:
            raise ValueError(f"{path}: expected all {len(keys)} historical positions")
        return rows

    t = matched(teacher)
    sources = {
        "repeat": repeat,
        **{k: Path("results") / v / "kld/raw.jsonl" for k, v in RUNS.items()},
    }
    scores = {k: legacy.score_student(t, matched(path)) for k, path in sources.items()}
    result = {}
    for name, s in scores.items():
        result[name] = {
            k: s[k] for k in ("positions", "windows", "mean", "top1", "ci95")
        }
        for changed, label in enumerate(["stable_ids", "changed_ids"]):
            vals = [v for key, v in s["per_pos"].items() if groups[key] == changed]
            result[name][label] = {"n": len(vals), "mean": statistics.mean(vals)}
    delta = legacy.paired_delta_vs_floor(scores["fp8"], scores["q4"])
    result["fp8_minus_q4"] = {key: delta[key] for key in ("delta_mean", "delta_ci95")}
    result["investigate_fp8"] = delta["delta_mean"] > 0
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--teacher", default=legacy.TEACHER_DEFAULT)
    p.add_argument("--repeat", default=legacy.FLOOR_DEFAULT)
    a = p.parse_args()
    print(json.dumps(audit(a.teacher, a.repeat), indent=2))
