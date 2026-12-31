"""Model identity and frozen body selection for the Muse-Glimmer 1.5 release."""

import hashlib
import json
import os
import subprocess
from pathlib import Path

from nano import message

MODEL = "meta-models/Muse-Glimmer-1.5-30B"
REPO = "unsloth/Muse-Glimmer-1.5-30B-GGUF"
REV = "3fd47b689ebdc2e160b537717cae869a85e1811a"
SOURCES = {
    "llama.cpp": "llama-v1.2.0",
    "gfx1151": "gfx1151-59b71652",
    "strix-llama": "strix-llama-0d74e79f",
}


def body(name, text):
    spec = json.loads(Path("data/muse-glimmer-1.5/speed.json").read_text())[name]
    value = message(text)
    if hashlib.sha256(value.encode()).hexdigest() != spec["sha256"]:
        raise ValueError(f"{name} Muse prompt changed")
    return value


def options(engine):
    if engine == "libosmos":
        return {"reasoning_effort": "high"}
    if engine == "loom":
        return {"top_k": 1, "top_p": 1}
    return {
        "cache_prompt": False,
        "ignore_eos": True,
        "top_k": 1,
        "top_p": 1,
        "chat_template_kwargs": {
            "current_date": "2026-12-22",
            "reasoning_strength": "high",
        },
    }


def osmos_build():
    version = os.getenv("MUSE_OSMOS_VERSION", "0.34.3")
    commit = {
        "0.34.3": "ca882b33276eda59a88920c48b9050d5fe2d4267",
        "0.39.1": "01a3adb5d573eb1b06999a91146303ac78a4b973",
    }[version]
    sdk = version == "0.39.1" and os.getenv("MUSE_SDK", "1") == "1"
    src = Path(".cache/libosmos-" + version.replace(".", "") + ("-sdk" if sdk else ""))
    if (
        subprocess.check_output(
            ["git", "-C", src, "rev-parse", "HEAD"], text=True
        ).strip()
        != commit
    ):
        raise ValueError("Unexpected Muse libosmos checkout")
    info = {"version": version, "commit": commit}
    if version == "0.39.1":
        info["sdk_build"] = sdk
        for binary in ("osmos-api", "osmos-serve"):
            with (src / "bin" / binary).open("rb") as stream:
                info[binary + "_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    return info
