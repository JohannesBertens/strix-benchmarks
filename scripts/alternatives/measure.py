"""Measure one alternative runtime with the shared cold speed protocol."""

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

from fetch_weights import FAF, LOOM

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flash"))
from run import execute

BASE = Path(".cache/next3")
DS = "DeepSeek-V4.1-Flash-1214-Strix-Halo-loom"
CONFIGS = {
    "hy-osmos": {
        "family": "hy41",
        "model": "hy4.1-flash",
        "engine": "libosmos",
        "version": "0.38.5",
        "build": "ae50f259f433c5466e4290ad36b15805247ec34c",
        "mode": "dfly2.1",
        "quant": "lossless INT4",
        "context": 262144,
        "sources": {
            "mrsirg97-rgb/Hy4.1-flash-INT4-GGUF": "6a27b5d0360639f0283f84d18f6e5531cb1b6013",
            "tencent/Hy4.1-flash": "e08355106a4203e212bc512c809912a28d2509ff",
        },
    },
    "faf": {
        "family": "qwen3.8-flash-next",
        "model": "qwen3.8-flash-next",
        "engine": "faf",
        "version": "2.3.1",
        "build": "e7e5cb43eb62c95a057e257b47dcedd1bd185c5f",
        "mode": "mtp-7",
        "quant": "stock FAF Q6/Q4/Q8",
        "context": 262144,
        "sources": FAF,
    },
    "ds-loom": {
        "family": "deepseek-1214",
        "model": "DeepSeek-V4.1-Flash-1214",
        "engine": "loom",
        "version": "0.3.0",
        "build": "15c1246d47763fabeed4217196fb4fcf0bf16299",
        "mode": "ar",
        "quant": "Mia EXL3 1.55 bpw",
        "context": 196608,
        "sources": LOOM,
    },
}
FILES = {
    "hy-osmos": ("libosmos", "libosmos/bin/osmos-api", "libosmos/bin/osmos-serve"),
    "faf": (
        None,
        "rpm/usr/bin/faf-server",
        "rpm/etc/faf/faf-server.qwen3.8-flash-next.conf",
    ),
    "ds-loom": (DS, DS + "/.venv-loom/bin/loom-serve"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=CONFIGS)
    parser.add_argument("--short", action="store_true")
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    if any(os.getenv(k) for k in ("MUSE_ENGINE", "NEMO_PROFILE", "PLAN", "FULL_HEAD")):
        parser.error("Unset conflicting engine overrides")
    meta = dict(CONFIGS[args.profile], profile=args.profile, slots=1)
    meta.update(
        phases={"speed": "running"},
        speed_protocol={
            "timing": "client",
            "short": args.short,
            "repeats": 1 if args.short else 3,
            "warmup_requests_per_suite": 1,
            "clients": 1,
        },
    )
    os.environ.update(MODE="ar", ALT_PROFILE=args.profile, ALT_MODEL=meta["model"])
    if not args.plan:
        repo, *files = FILES[args.profile]
        if repo is None:
            rpm = BASE / "rpm/faf-2.3.1-1.x86_64.rpm"
            with rpm.open("rb") as f:
                sha = hashlib.file_digest(f, "sha256").hexdigest()
            if (
                sha
                != "cd659b064bb3c7e8160c48d2d0566d812477d00e8b18fe82951e72ceb33ecdc9"
            ):
                raise ValueError("Unexpected FAF RPM")
            meta["rpm_sha256"] = sha
        else:
            head = subprocess.check_output(
                ["git", "-C", BASE / repo, "rev-parse", "HEAD"], text=True
            )
            if head.strip() != meta["build"]:
                raise ValueError("Unexpected source revision")
        meta["binaries"] = {}
        for file in files:
            with (BASE / file).open("rb") as f:
                meta["binaries"][file] = hashlib.file_digest(f, "sha256").hexdigest()
    execute(args, meta, "alternatives", meta["family"])


if __name__ == "__main__":
    main()
