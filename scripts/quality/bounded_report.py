"""Verify matching bounded quality and tool captures before exporting summaries."""

import argparse
import json
from pathlib import Path

from compare import compare
from ledger import write_index
from tool_report import collect, markdown


def export(quality, tools, output):
    for source, path in zip(quality, tools, strict=True):
        meta = json.loads((path / "run.json").read_text())
        if Path(meta["source"]).resolve() != source.resolve():
            raise ValueError(f"Unmatched tool source {path}")
    rows = collect(tools, bounded=True)
    compare(quality, output, bounded=True)
    write_index(output / "answers.jsonl", quality)
    for ext, text in [
        ("json", json.dumps(rows, indent=2) + "\n"),
        ("md", markdown(rows)),
    ]:
        with (output / f"tools.{ext}").open("x") as stream:
            stream.write(text)
    print(markdown(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("quality", type=Path, nargs=3)
    parser.add_argument("tools", type=Path, nargs=3)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    export(args.quality, args.tools, args.output)
