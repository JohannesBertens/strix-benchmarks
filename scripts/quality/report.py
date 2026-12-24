"""Verify a quality capture and print a Markdown score table."""

import argparse
import json
import time
from pathlib import Path

from run import COUNTS, bench, summarize


def report(root, wait):
    phase = root / "quality"
    while True:
        try:
            meta = json.loads((root / "run.json").read_text())
        except json.JSONDecodeError:
            time.sleep(1)
            meta = json.loads((root / "run.json").read_text())
        status = meta["phases"]["quality"]
        if not wait or status != "running":
            break
        time.sleep(30)
    complete = status == "complete"
    summary = json.loads((phase / "summary.json").read_text()) if complete else {}
    lines = [
        f"# Model quality · {root.name} · {status}",
        "",
        f"{meta['engine']} {meta['version']} {meta['mode']} · {meta['model']}",
        "",
        "| Benchmark | Scored / planned | Correct | Accuracy | Truncated |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, count in COUNTS.items():
        path = phase / (name + ".jsonl")
        rows = bench.rows(path) if path.exists() else []
        if len({r["id"] for r in rows}) != len(rows) or len(rows) > count:
            raise ValueError(f"{name} duplicate or excess rows")
        stats = summarize(rows) if rows else {}
        if complete and (len(rows) != count or stats != summary[name]):
            raise ValueError(f"{name} incomplete or inconsistent evidence")
        if rows:
            lines.append(
                f"| {name} | {len(rows)} / {count} | {stats['correct']} | "
                f"{stats['accuracy']:.2%} | {stats['truncated']} |"
            )
        else:
            lines.append(f"| {name} | 0 / {count} | — | — | — |")
    text = "\n".join(lines) + "\n"
    if wait and complete:
        (phase / "report.md").write_text(text)
    print(text)
    if status == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument(
        "--wait", action="store_true", help="write quality/report.md on completion"
    )
    args = parser.parse_args()
    report(args.root, args.wait)
