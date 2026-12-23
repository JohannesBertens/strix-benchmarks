"""Disable Loom prefix and session reuse in the run-local package."""

import json
import shutil
import sys
from pathlib import Path


def prepare(src, dst, slots, *, container=False):
    dst.mkdir()
    for path in src.iterdir():
        if path.name != "model.json" and not path.name.startswith("."):
            if not container:
                (dst / path.name).symlink_to(path.resolve())
            elif path.name == "parameter":
                (dst / path.name).mkdir()
            elif path.is_dir():
                shutil.copytree(path, dst / path.name)
            else:
                shutil.copyfile(path, dst / path.name)
    card = json.loads((src / "model.json").read_text())
    card["presets"]["chat"]["execution"].update(
        rows=slots, prefix_cache_capacity=0, session_cache_capacity=0
    )
    (dst / "model.json").write_text(json.dumps(card, indent=2))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
