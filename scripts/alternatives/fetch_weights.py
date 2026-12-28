"""Download the pinned stock FAF or DeepSeek Loom inputs and check file digests."""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flash"))
from download import fetch

ROOT = Path(os.environ.get("MODELS", Path.home() / "models"))
FAF = {"Cheblan/Qwen3.8-Flash-Next-faf": "b11c238a94c90b24ae9547ffa4c0dbcf852aa682"}
LOOM = {
    "Mia-AiLab/DeepSeek-V4.1-Flash-1214-One-DGX-Spark": "79cfc0c795b7a4035e0ea4f74bc79d8fd47cb7a0",
    "deepseek-ai/DeepSeek-V4.1-Flash-1214": "1589ebaad349c28fa53ee02584ff0b48c1728522",
}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=["faf", "loom"])
    args = parser.parse_args()
    if args.profile == "faf":
        for repo, rev in FAF.items():
            fetch(
                repo,
                rev,
                ROOT / "qwen3.8-flash-next/faf",
                {},
                lambda p, repo=repo: (
                    p
                    in (
                        "weights.faf",
                        "tokenizer.json",
                        "generation_config.json",
                        "ngram.table",
                        "config.json",
                    )
                ),
            )
    else:
        for repo, rev in LOOM.items():
            path = ROOT / "ds41-1214" / repo.split("/")[1]
            fetch(
                repo,
                rev,
                path,
                {},
                lambda p, repo=repo: (
                    repo.startswith("Mia-")
                    or p
                    in (
                        "model-00047-of-00048.safetensors",
                        "model-00048-of-00048.safetensors",
                    )
                ),
            )
