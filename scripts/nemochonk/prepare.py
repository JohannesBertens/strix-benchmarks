"""Make a run-local Loom speed package without changing the installed model."""

import json
import sys
from pathlib import Path


def prepare(source, target, preset="chat-1m"):
    card = json.loads((source / "model.json").read_text())
    assets = ["program", "parameter", "tokenizer.json"]
    if preset != "chat-1m":
        model = card["model"]
        name = preset.split("-")[0].upper()
        if (
            model["id"] != f"Mistral-5-Nano-Ciru-{name}"
            or model["origin"]["repository"]
            != "mistralai/NemoChonk-Nano-95B-A7B-Preview"
        ):
            raise ValueError(f"Unexpected Ciru pack for {preset}")
        # Use the common served ID only on the run-local copy.
        model["id"] = model["origin"]["repository"]
        assets.extend(["weights.loom", "llm_config.json"])
    card["presets"][preset]["execution"].update(
        prefix_cache_capacity=0, session_cache_capacity=0
    )
    target.mkdir(parents=True)
    for asset in assets:
        (target / asset).symlink_to((source / asset).resolve(strict=True))
    (target / "model.json").write_text(
        json.dumps(card, indent=2, ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])
