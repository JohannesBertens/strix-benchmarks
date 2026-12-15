"""Compatibility entry point for a single attached chat speed suite."""

import os
import sys
from pathlib import Path

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "suite":
        raise SystemExit("usage: chat.py suite OUTPUT.jsonl")
    os.execl(
        sys.executable,
        sys.executable,
        str(Path(__file__).with_name("bench-speed.py")),
        sys.argv[2],
        "--engine",
        "loom",
        "--model",
        os.environ["MODEL"],
        "--base",
        os.getenv("BASE", "http://127.0.0.1:18088"),
    )
