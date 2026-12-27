"""Run Tool Eval Bench with Hard Mode on a speed-tested Flash configuration."""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT / "scripts/flash-next"))
from profiles import PROFILES

CONFIGS = {
    "masterclass": ("mistral-5-flash", "flash", "low"),
    "halogen": ("qwen3.8-flash-next", "flash-next", "low"),
    "fitq2": ("hy41", "hy41", "high"),
    "htr-155": ("deepseek-1214", "htr", "low"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=CONFIGS)
    profile = parser.parse_args().profile
    if any(os.getenv(k) for k in ("MUSE_ENGINE", "NEMO_PROFILE", "PLAN", "FULL_HEAD")):
        parser.error("Unset conflicting engine overrides")
    from tools import run_suite

    source, meta, launcher = configure(profile)
    run_suite(source, "bounded", meta["model"], meta, launcher)


def configure(profile):
    family, launcher, effort = CONFIGS[profile]
    folder = Path("results") / family
    comparison = json.loads((folder / "speed.json").read_text())
    selected = max(comparison, key=lambda row: row["decode"])
    if selected["profile"] != profile:
        raise ValueError("Selected configuration is not the decode leader")
    source = folder / profile / selected["run"]
    speed = json.loads((source / "run.json").read_text())
    if speed["profile"] != profile or speed["phases"] != {"speed": "complete"}:
        raise ValueError("Incomplete speed evidence")
    if profile == "masterclass":
        os.environ["FLASH_PROFILE"] = profile
    elif profile == "halogen":
        if speed["digest"] != PROFILES[profile]["digest"]:
            raise ValueError("Halogen digest changed")
        os.environ.update(NEXT_ENGINE=profile, NEXT_DIGEST=speed["digest"])
    elif profile == "htr-155":
        binary = ROOT / ".cache/htr/HTR-Loom-Serve-DeepSeek-v0.0.6-linux-x86_64-gfx1151/build/dsv41-loom-serve"
        with binary.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != speed["binary_sha256"]:
                raise ValueError("HTR binary changed")
        os.environ["HTR_CONTEXT"] = str(speed["context"])
    else:
        os.environ["STRIX_TOOL_EVAL"] = "1"
        with (ROOT / ".cache/warpgrid/src/warpgrid").open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != speed["binary_sha256"]:
                raise ValueError("WarpGrid binary changed")
    os.environ["MODE"] = speed["mode"] if profile not in ("fitq2", "htr-155") else "ar"
    meta = {k: speed[k] for k in (
        "engine", "model", "profile", "mode", "version", "revision", "digest",
        "sources", "binary_sha256", "wheel_sha256", "quant",
    ) if k in speed}
    meta.update(concurrency=1, temperature=0, options={"reasoning_effort": effort})
    return source, meta, launcher


if __name__ == "__main__":
    main()
