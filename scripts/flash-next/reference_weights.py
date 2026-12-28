"""Fetch the official text teacher snapshot, reserving room for local logits."""

import argparse
import os
from pathlib import Path
import shutil
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flash"))
from download import fetch

REPO = "Qwen/Qwen3.8-Flash-Next"
REVISION = "812d96e10a0dd82b69d749e68693698cf6c36daa"
DIRECTORY = Path(os.environ.get("MODELS", Path.home() / "models")) / (
    REPO + "-" + REVISION[:8]
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reserve-gb", type=int, default=125)
    parser.add_argument("--wait", action="store_true")
    args = parser.parse_args()

    def include(name):
        if name not in (
            "config.json",
            "model.safetensors.index.json",
            "tokenizer.json",
        ) and not name.endswith(".safetensors"):
            return False
        if not (DIRECTORY / name).exists():
            while shutil.disk_usage(DIRECTORY).free < (args.reserve_gb + 6) * 10**9:
                if not args.wait:
                    raise OSError("Restore free space before fetching the next shard")
                time.sleep(60)
        return True

    fetch(REPO, REVISION, DIRECTORY, {}, include)


if __name__ == "__main__":
    main()
