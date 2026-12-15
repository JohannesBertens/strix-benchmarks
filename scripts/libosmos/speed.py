"""Compatibility entry point for a single attached libosmos speed suite."""

import os
import sys
from pathlib import Path

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "suite":
        raise SystemExit("usage: speed.py suite OUTPUT.jsonl")
    client = Path(__file__).resolve().parents[1] / "common/bench-speed.py"
    os.execl(
        sys.executable,
        sys.executable,
        str(client),
        sys.argv[2],
        "--engine",
        "libosmos",
        "--model",
        "osmos-qwen4-35b-a3b-fp8",
        "--extra-json",
        '{"chat_template_kwargs":{"enable_thinking":false}}',
    )
