"""Replay every Flash speed export from saved evidence without using a GPU."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

EXPORTS = {
    "mistral-5-flash": "flash",
    "qwen3.8-flash-next": "flash-next",
    "hy41": "hy41",
    "deepseek-1214": "htr",
    "qwen3.8-flash-next/faf": "alternatives",
    "hy41/hy-osmos": "alternatives",
    "deepseek-1214/ds-loom": "alternatives",
}


def main():
    with TemporaryDirectory() as tmp:
        for folder, adapter in EXPORTS.items():
            base = Path("results") / folder
            saved = json.loads((base / "speed.json").read_text())
            family = base.parent if adapter == "alternatives" else base
            runs = [family / p["profile"] / p["run"] for p in saved]
            out = Path(tmp) / (base.name + ".json")
            subprocess.run(
                [sys.executable, f"scripts/{adapter}/export.py", *runs, out], check=True
            )
            if saved != json.loads(out.read_text()):
                raise ValueError(f"Export drift in {folder}")
            print(folder, "verified", len(saved), "profiles")


if __name__ == "__main__":
    main()
