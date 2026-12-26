"""Recompute the three raw Qwen Flash-Next speed profiles."""

import argparse
import json
import sys
from pathlib import Path

from profiles import FAMILY, PROFILES

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from flash_speed import summarize

SIZES = {
    "prose_4k": 3669,
    "code_4k": 5079,
    "prose_32k": 31269,
    "code_32k": 43441,
    "prose_128k": 126126,
    "code_128k": 175533,
}


def profile(path, key):
    meta = json.loads((path / "run.json").read_text())
    cfg = PROFILES[key]
    if (
        path.parent.name != key
        or meta["profile"] != key
        or meta["engine"] != key
        or meta["model"] != FAMILY
        or any(meta[k] != v for k, v in cfg.items())
        or meta["phases"] != {"speed": "complete"}
        or meta["speed_protocol"]
        != {
            "timing": "client",
            "short": False,
            "repeats": 3,
            "warmup_requests_per_suite": 1,
            "prompt": "raw",
            "launches_per_repeat": 3 if key == "crucible" else 1,
            "context": 196608 if key == "crucible" else 262144,
        }
    ):
        raise ValueError(f"Unmatched full run {path}")
    return summarize(path, meta, SIZES, lambda text: text, {0}, cfg)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs=3)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    profiles = [
        profile(path, key) for path, key in zip(args.runs, PROFILES, strict=True)
    ]
    with args.output.open("x") as f:
        print(json.dumps(profiles, indent=2), file=f)


if __name__ == "__main__":
    main()
