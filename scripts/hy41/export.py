"""Recompute the single-client WarpGrid FITQ 2.0 summary."""

import argparse
import json
import sys
from pathlib import Path

from measure import MODEL, REVISION

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from flash_speed import summarize
from nano import message

SIZES = {
    "prose_4k": 3317,
    "code_4k": 4249,
    "prose_32k": 28257,
    "code_32k": 36308,
    "prose_128k": 114038,
    "code_128k": 146649,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    meta = json.loads((args.run / "run.json").read_text())
    expected = {
        "model": MODEL,
        "engine": "warpgrid",
        "profile": "fitq2",
        "version": "0.12.0",
        "build": "1b43920ff3859fbae6c32d49370a30f593f87ca1",
        "revision": REVISION,
        "mode": "dfly2.1",
        "slots": 4,
        "context": 262144,
        "prefill_capacity": 2048,
        "kv": "fp8",
        "slot_prefix_matching": False,
        "draft_k": 4,
        "phases": {"speed": "complete"},
        "speed_protocol": {
            "timing": "client",
            "short": False,
            "repeats": 3,
            "warmup_requests_per_suite": 1,
            "clients": 1,
        },
    }
    if any(meta[k] != v for k, v in expected.items()):
        raise ValueError("Unexpected WarpGrid configuration")
    summary = summarize(
        args.run, meta, SIZES, message, range(512), {"revision": REVISION}
    )
    with args.output.open("x") as f:
        print(json.dumps([summary], indent=2), file=f)


if __name__ == "__main__":
    main()
