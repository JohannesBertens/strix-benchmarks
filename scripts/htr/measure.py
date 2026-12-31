"""DeepSeek V4.1 Flash 1214 on HTR-Loom-Serve-DeepSeek."""

import argparse
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flash"))
from download import fetch
from run import execute

REPO = "hstolte/DeepSeek-V4.1-Flash-1214-HTR-1.55BPW"
REVISION = "ff555c9b8d3b523340a3944e177021de6d183d67"
FAMILY = "deepseek-1214"
PROFILE = "htr-155"
VERSION = os.getenv("HTR_VERSION", "0.0.6")
BUILDS = {
    "0.0.6": (
        "acf6cb5eb72571f70c78cd7d36a8c7148af6427e",
        "9af18bbe24790064a1231e323cf3a57732efd81dbd14ebc08f43dce09d90f5ca",
    ),
    "0.0.7": (
        "6832be0aadd966ed009d8b9c668d3f28c16ef533",
        "878e93315a9e0922d67ce07ed1967a94877d0e6c3ebcd644465cf488bd2c3500",
    ),
}
BUILD, SHA = BUILDS[VERSION]
BINARY = Path(
    f".cache/htr/HTR-Loom-Serve-DeepSeek-v{VERSION}-linux-x86_64-gfx1151/build/dsv41-loom-serve"
)
ROOT = Path(os.environ.get("MODELS", Path.home() / "models")) / FAMILY / PROFILE


def configuration(short):
    return {
        "model": "deepseek-v4.1-flash",
        "engine": "htr",
        "profile": PROFILE,
        "revision": REVISION,
        "version": VERSION,
        "build": BUILD,
        "binary_sha256": SHA,
        "mode": "dspark-5",
        "quant": "HTR-W1.1 1.55 bpw",
        "context": 32768 if short else 196608,
        "slots": 1,
        "prefill_capacity": 2048,
        "engram_cache_mib": 1024,
        "ced_tail": 0,
        "prefix_cache_mib": 0,
        "disk_kv_cache": False,
        "speed_protocol": {
            "timing": "client",
            "short": short,
            "repeats": 1 if short else 3,
            "warmup_requests_per_suite": 1,
            "clients": 1,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--short", action="store_true")
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    args.profile = PROFILE
    if args.download:
        fetch(
            REPO,
            REVISION,
            ROOT,
            {},
            lambda p: not p.startswith(("assets/", "hessians_dense/")),
        )
        return
    if any(os.getenv(k) for k in ("MUSE_ENGINE", "NEMO_PROFILE", "PLAN", "FULL_HEAD")):
        parser.error("Unset conflicting engine overrides")
    meta = configuration(args.short)
    meta["phases"] = {"speed": "running"}
    os.environ.update(MODE="ar", HTR_CONTEXT=str(meta["context"]))
    if not args.plan:
        with BINARY.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != meta["binary_sha256"]:
                raise ValueError("Unexpected HTR build")
    execute(args, meta, "htr", FAMILY)


if __name__ == "__main__":
    main()
