"""Make a run-local Loom speed package without changing the installed model."""

import json
import sys
from pathlib import Path


def prepare(source, target):
    card = json.loads((source / "model.json").read_text())
    card["presets"]["chat-1m"]["execution"].update(
        prefix_cache_capacity=0, session_cache_capacity=0
    )
    target.mkdir(parents=True)
    for asset in ("program", "parameter", "tokenizer.json"):
        (target / asset).symlink_to((source / asset).resolve(strict=True))
    (target / "model.json").write_text(
        json.dumps(card, indent=2, ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
