"""WarpGrid Hy4.1-flash FITQ 2.0 on Strix Halo."""

import argparse
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flash"))
from download import fetch
from run import execute

REVISION = "767c77fedac6bdad567366017affad228492f202"
MODEL = "Hy4.1-flash-FITQ2"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--short", action="store_true")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    args.profile = "fitq2"
    if args.download:
        root = (
            Path(os.environ.get("MODELS", Path.home() / "models"))
            / "hy41"
            / args.profile
        )
        fetch("cglab-org/Hy4.1-flash-FITQ2-3.05bpw", REVISION, root, {}, lambda p: True)
        return
    if any(os.getenv(k) for k in ("MUSE_ENGINE", "NEMO_PROFILE", "PLAN")):
        parser.error("Unset conflicting engine overrides")
    os.environ["MODE"] = "ar"
    meta = {
        "model": MODEL,
        "engine": "warpgrid",
        "version": "0.12.0",
        "build": "1b43920ff3859fbae6c32d49370a30f593f87ca1",
        "revision": REVISION,
        "profile": args.profile,
        "mode": "dfly2.1",
        "quant": "FITQ 2.0 3.05 bpw",
        "slots": 4,
        "context": 262144,
        "prefill_capacity": 2048,
        "kv": "fp8",
        "slot_prefix_matching": False,
        "draft_k": 4,
        "phases": {"speed": "running"},
        "speed_protocol": {
            "timing": "client",
            "short": args.short,
            "repeats": 1 if args.short else 3,
            "warmup_requests_per_suite": 1,
            "clients": 1,
        },
    }
    if not args.plan:
        with Path(".cache/warpgrid/src/warpgrid").open("rb") as f:
            meta["binary_sha256"] = hashlib.file_digest(f, "sha256").hexdigest()
    execute(args, meta, "hy41", "hy41")


if __name__ == "__main__":
    main()
