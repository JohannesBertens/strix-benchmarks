"""One text-only Qwen3.8 Flash-Next pack per engine."""

import os
import re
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


DEEPSEEK = ("htr-155", "ds-loom")
DS_FAMILY = "deepseek-1214"


def ds_tokenizer():
    import hashlib

    for path in [
        ROOT.parent / DS_FAMILY / "htr-155/tokenizer.json",
        ROOT.parent / "ds41-1214/DeepSeek-V4.1-Flash-1214-One-DGX-Spark/tokenizer.json",
    ]:
        if path.exists():
            if (
                hashlib.sha256(path.read_bytes()).hexdigest()
                != "c90dfa01249db1be4245780a052ede752e1361c612ac6d08e2bdada7d599476b"
            ):
                raise ValueError(f"Unexpected DeepSeek tokenizer {path}")
            return path
    raise FileNotFoundError("DeepSeek tokenizer.json")


def ds_settings(engine, workload):
    import json

    base = Path("results") / DS_FAMILY / engine
    summary = json.loads(
        ((base if engine == "ds-loom" else base.parent) / "speed.json").read_text()
    )[0]
    if engine == "htr-155" and os.getenv("HTR_SPEED_RUN"):
        run = os.environ["HTR_SPEED_RUN"]
        if not re.fullmatch(r"[0-9]{8}T[0-9]{6}\.[0-9]{6}Z", run):
            raise ValueError("HTR_SPEED_RUN must be a UTC run directory name")
        summary = {"run": run}
    source = json.loads((base / summary["run"] / "run.json").read_text())
    if engine == "htr-155" and (
        source["version"] != os.getenv("HTR_VERSION", "0.0.6")
        or source["speed_protocol"]["short"]
    ):
        raise ValueError("Select a matching full capture with HTR_SPEED_RUN")
    if source["phases"]["speed"] != "complete" or source["profile"] != engine:
        raise ValueError("Invalid DeepSeek baseline")
    matched = workload in ("control", "32k")
    return {
        "model": source["model"],
        "mode": source["mode"],
        "version": source["version"],
        "quant": source["quant"],
        "build": source["build"],
        "speed": summary["run"],
        "slots": 4,
        "context": 36864 if engine == "htr-155" else 147456,
        "api": "raw" if matched else "chat",
        "options": {"ignore_eos": True} if matched else {"reasoning_effort": "low"},
    }


# These servers expose the native chat API for the shared wave prompts.
CHAT_FAMILIES = {
    "fitq2": "hy41",
    "hy-osmos": "hy41",
    "masterclass": "mistral-5-flash",
    "crown": "mistral-5-flash",
}


def chat_settings(profile):
    import json

    base = Path("results") / CHAT_FAMILIES[profile]
    summary = (base / profile if profile == "hy-osmos" else base) / "speed.json"
    run = next(
        r["run"] for r in json.loads(summary.read_text()) if r["profile"] == profile
    )
    src = json.loads((base / profile / run / "run.json").read_text())
    if src["profile"] != profile or src["phases"]["speed"] != "complete":
        raise ValueError("Invalid speed baseline")
    meta = {
        k: src[k]
        for k in (
            "model",
            "mode",
            "version",
            "quant",
            "revision",
            "build",
            "binary_sha256",
            "wheel_sha256",
            "sources",
        )
        if k in src
    }
    meta.update(
        speed=run,
        slots=4,
        context=32768,
        api="chat",
        options={"reasoning_effort": "low"},
    )
    if profile == "fitq2":
        meta["context"] = 262144
    if profile in ("masterclass", "crown"):
        meta.update(slots=1, context=196608)
    return meta
