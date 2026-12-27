"""Disable cache reuse on a private card for each server launch."""

import os
import hashlib
import json
import sys
from pathlib import Path

src, dst = map(Path, sys.argv[1:])
card = json.loads((src / "model.json").read_text())
if card["model"]["id"] != "mistral-5-flash-422b-" + src.name:
    raise ValueError("Unexpected pack")
if (
    hashlib.sha256((src / "tokenizer.json").read_bytes()).hexdigest()
    != "7137a3a511fd7f61c9ce01d9f80fcefb37648d5d8e4aceaa708599d69e753672"
):
    raise ValueError("Unexpected tokenizer")
execution = card["presets"]["chat"]["execution"]
if execution["draft_depth"] != 3:
    raise ValueError("Expected MTP-3")
execution.update(
    prefix_cache_capacity=0,
    session_cache_capacity=0,
    rows=1,
    prefill_capacity=1024,
    context_capacity=196608,
    max_tokens=16384 if os.getenv("FLASH_QUALITY") == "1" else 4096,
)
# Text-only speed never calls the independent Pixtral image component.
source = card["programs"]["source"]
for kind in ("inputs", "libraries"):
    source[kind] = [
        f
        for f in source[kind]
        if not isinstance(f, str) or not f.startswith("program/vision_")
    ]
chat = card["services"]["chat"]
del chat["components"]
chat["interface"]["input"].remove("images")
del card["variants"]["gguf"]["services"]["chat"]["parameters"]["vision"]
dst.mkdir()
for name in [
    "program",
    "parameter",
    "tokenizer.json",
    "llm_config.json",
    "weights.loom",
]:
    (dst / name).symlink_to((src / name).resolve(strict=True))
(dst / "model.json").write_text(json.dumps(card, indent=2) + "\n")
