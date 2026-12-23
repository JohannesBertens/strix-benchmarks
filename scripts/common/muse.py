"""Model identity and frozen body selection for the Muse-Glimmer 1.5 release."""

import hashlib
import json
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
