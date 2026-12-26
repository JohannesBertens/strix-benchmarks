"""Measure the stock Qwen3.8 Flash-Next packs on the original raw Qwen speed fixtures."""

import argparse
import os
import sys
from pathlib import Path

from profiles import FAMILY, PROFILES

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flash"))
from run import execute


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("--short", action="store_true")
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    if any(os.getenv(k) for k in ("MUSE_ENGINE", "NEMO_PROFILE", "PLAN", "FULL_HEAD")):
        parser.error("Unset conflicting engine overrides")
    profile = args.profile
    cfg = PROFILES[profile]
    os.environ.update(NEXT_ENGINE=profile, MODE=cfg["mode"], NEXT_DIGEST=cfg["digest"])
    meta = {
        "model": FAMILY,
        "engine": profile,
        "profile": profile,
        **cfg,
        "phases": {"speed": "running"},
        "speed_protocol": {
            "timing": "client",
            "short": args.short,
            "repeats": 1 if args.short else 3,
            "warmup_requests_per_suite": 1,
            "prompt": "raw",
            "launches_per_repeat": 3 if profile == "crucible" and not args.short else 1,
            "context": 196608 if profile == "crucible" else 262144,
        },
    }
    execute(args, meta, "flash-next", FAMILY)


if __name__ == "__main__":
    main()
