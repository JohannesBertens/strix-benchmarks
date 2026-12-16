"""Compatibility entry point for a single attached 8k speed suite."""

import os
import sys
from pathlib import Path

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: short.py MODEL OUTPUT.jsonl")
    client = Path(__file__).resolve().parents[1] / "common/bench-speed.py"
    os.execl(
        sys.executable,
        sys.executable,
        str(client),
        sys.argv[2],
        "--short",
        "--engine",
        "libstrix",
        "--model",
        sys.argv[1],
    )
