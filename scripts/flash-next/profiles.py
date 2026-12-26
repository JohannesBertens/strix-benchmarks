"""One text-only Qwen3.8 Flash-Next pack per engine."""

import os
from pathlib import Path

FAMILY = "qwen3.8-flash-next"
ROOT = Path(os.environ.get("MODELS", Path.home() / "models")) / FAMILY
PROFILES = {
    "crucible": {
        "version": "0.58.2",
        "mode": "mtp",
        "quant": "EXL3 4.05bpw_h6_ng6",
        "digest": "sha256:c5b9968324429287e86134fb9246f98b1872addf109366cfaa3d78e97c0676be",
        "sources": {
            "turboderp/Qwen3.8-Flash-Next-exl3": "55a732e0c4c3d4614bc42b68493bb930d9b02c0a"
        },
    },
    "halogen": {
        "version": "0.24.2",
        "mode": "mtp",
        "quant": "HT43 + R2 HT4",
        "digest": "sha256:5ae3e6ddc246bc04defd8dd66355b4efb27ad9f33f4a71b79fa793316bf1250c",
        "sources": {
            "peonist-ai/halogen-qwen3.8-flash-next": "4bc204779b61bee95684b5a833dc15f01bd38575"
        },
    },
    "gufo": {
        "version": "0.45.0",
        "mode": "dflash2",
        "quant": "UD-Q4_K_XL + DFlash2 Q4_K_M",
        "digest": "sha256:1a01863b63d4342e5c0f2ca0fc2be33e152421cee1f3f1ffc2b1a37603d25946",
        "sources": {
            "unsloth/Qwen3.8-Flash-Next-GGUF": "f5d175de2cf7f720d45d6064019a81fcf056e986",
            "incoai/Qwen3.8-Flash-Next-DFlash2-GGUF": "4f5a39be8f0a9e9a573ac9824251830a8f4096d9",
        },
    },
}
