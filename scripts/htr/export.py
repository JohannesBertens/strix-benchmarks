"""Validate the full 1214 HTR speed capture before exporting the dashboard data."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from flash_sizes import DEEPSEEK as SIZES
from flash_speed import summarize
from measure import REVISION, configuration
from nano import message


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    meta = json.loads((args.run / "run.json").read_text())
    expected = configuration(False)
    expected["phases"] = {"speed": "complete"}
    if any(meta[k] != v for k, v in expected.items()):
        raise ValueError("Unexpected HTR configuration")
    summary = summarize(
        args.run, meta, SIZES, message, range(512), {"revision": REVISION}
    )
    with args.output.open("x") as f:
        print(json.dumps([summary], indent=2), file=f)


if __name__ == "__main__":
    main()
