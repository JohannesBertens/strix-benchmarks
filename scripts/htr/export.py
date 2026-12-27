"""Validate the full 1214 HTR speed capture before exporting the dashboard data."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from flash_speed import summarize
from measure import REVISION, configuration
from nano import message

# Token counts using the pinned tokenizer, before the server's chat template.
SIZES = {
    "prose_4k": 3313,
    "code_4k": 4307,
    "prose_32k": 28258,
    "code_32k": 36786,
    "prose_128k": 114021,
    "code_128k": 148571,
}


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
