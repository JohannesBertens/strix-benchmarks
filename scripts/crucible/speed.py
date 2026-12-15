"""Compatibility entry point for managed Crucible HTTP speed runs."""

import fcntl
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: speed.py OUTPUT_DIRECTORY")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
    from benchmark import ROOT, VERSIONS, speed, telemetry, write

    out = Path(sys.argv[1]).resolve()
    out.mkdir(exist_ok=True)
    if any(out.iterdir()):
        raise SystemExit("choose an empty output directory")
    os.chdir(ROOT)
    mode = os.environ.setdefault("MODE", "ar")
    meta = {
        "engine": "crucible",
        "version": os.getenv("VERSION", VERSIONS["crucible"]),
        "mode": mode,
    }
    with (ROOT / "results/.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            with telemetry(out, meta):
                speed("crucible", mode, out, attached=False)
        finally:
            write(out / "run.json", meta)
