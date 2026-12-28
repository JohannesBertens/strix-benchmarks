"""Recompute a completed alternative against the corresponding family's fixtures."""

import argparse
import json
from pathlib import Path

import measure
from flash_sizes import DEEPSEEK, FLASH_NEXT, HY41
from flash_speed import summarize
from nano import message


def export(path):
    meta = json.loads((path / "run.json").read_text())
    profile = meta["profile"]
    expected = measure.CONFIGS[profile]
    if (
        any(meta.get(k) != v for k, v in expected.items())
        or meta["phases"] != {"speed": "complete"}
        or meta["speed_protocol"]
        != {
            "timing": "client",
            "short": False,
            "repeats": 3,
            "warmup_requests_per_suite": 1,
            "clients": 1,
        }
        or meta["slots"] != 1
        or not meta["binaries"]
    ):
        raise ValueError(f"Unexpected configuration in {path}")
    sizes = {"hy-osmos": HY41, "faf": FLASH_NEXT, "ds-loom": DEEPSEEK}[profile]
    raw = profile == "faf"
    return summarize(
        path,
        meta,
        sizes,
        (lambda x: x) if raw else message,
        {0} if raw else range(512),
        expected,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    summary = export(args.run)
    with args.output.open("x") as f:
        print(json.dumps([summary], indent=2), file=f)
