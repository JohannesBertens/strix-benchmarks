"""Recalculate the two speed profiles from cold, full-length client streams."""

import argparse
import json
import sys
from pathlib import Path

from download import REVISIONS, WHEEL

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from flash_speed import summarize
from nano import message

SIZES = {
    "prose_4k": 3363,
    "code_4k": 4233,
    "prose_32k": 28697,
    "code_32k": 36150,
    "prose_128k": 115830,
    "code_128k": 146007,
}


def profile(path):
    meta = json.loads((path / "run.json").read_text())
    key = meta["profile"]
    if (
        path.parent.name != key
        or meta["revision"] != REVISIONS[key]
        or meta["wheel_sha256"] != WHEEL
        or not meta["text_only"]
        or meta["rows"] != 1
        or meta["context"] != 196608
        or meta["prefill_capacity"] != 1024
        or meta["draft_depth"] != 3
        or meta["model"] != "mistral-5-flash-422b-" + key
        or meta["phases"] != {"speed": "complete"}
        or meta["speed_protocol"]
        != {
            "timing": "client",
            "repeats": 3,
            "short": False,
            "warmup_requests_per_suite": 1,
            "prefix_cache_capacity": 0,
            "session_cache_capacity": 0,
        }
        or meta["reasoning_effort"] != "low"
        or meta["mode"] != "mtp"
        or meta["version"] != "0.3.0+ciru.6"
    ):
        raise ValueError(f"Unmatched full run {path}")
    return summarize(
        path, meta, SIZES, message, range(256), {"revision": meta["revision"]}
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs=2)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    profiles = [profile(path) for path in args.runs]
    if [p["profile"] for p in profiles] != list(REVISIONS) or [
        c["input"] for c in profiles[0]["cases"]
    ] != [c["input"] for c in profiles[1]["cases"]]:
        raise ValueError("Supply matching MASTERCLASS and CROWN captures in that order")
    with args.output.open("x") as f:
        print(json.dumps(profiles, indent=2), file=f)


if __name__ == "__main__":
    main()
