"""Resume the Flash Next or DeepSeek matrix without replacing existing captures."""

import argparse
from oom import confirmed
import json
from pathlib import Path
import subprocess as sp
import sys
import time
from profiles import FAMILY, PROFILES, DEEPSEEK, DS_FAMILY, CHAT_FAMILIES

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from benchmark import unoccupied, ROOT

REPEATS = {"control": 3, "short": 1, "chat": 3, "32k": 3}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "profile", choices=["faf", *PROFILES, *DEEPSEEK, *CHAT_FAMILIES]
    )
    parser.add_argument("--workload", choices=REPEATS, action="append")
    args = parser.parse_args()
    base = (
        ROOT
        / "results"
        / (
            DS_FAMILY
            if args.profile in DEEPSEEK
            else CHAT_FAMILIES.get(args.profile, FAMILY)
        )
        / args.profile
    )
    failed = []
    for workload in args.workload or (
        ("chat", "short")
        if args.profile == "ds-loom" or args.profile in CHAT_FAMILIES
        else REPEATS
    ):
        complete = []
        for path in sorted(base.glob("*/run.json")):
            meta = json.loads(path.read_text())
            if meta.get("workload") == workload and (
                meta["phases"].get("waves") == "complete"
                or (meta["engine"] == "ds-loom" and confirmed(path.parent))
            ):
                complete.append(path.parent)
        for _ in range(len(complete), REPEATS[workload]):
            for attempt in range(16):
                try:
                    unoccupied()
                    break
                except OSError:
                    if attempt == 15:
                        raise
                    time.sleep(5)
            cmd = [
                sys.executable,
                Path(__file__).with_name("load.py"),
                args.profile,
                workload,
            ]
            if sp.run(cmd, cwd=ROOT).returncode:
                failed.append(workload)
                break
    if failed:
        raise SystemExit(f"Review failed phases: {failed}")


if __name__ == "__main__":
    main()
