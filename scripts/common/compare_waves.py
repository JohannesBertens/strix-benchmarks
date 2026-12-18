"""Recompute both workload scores and compare matched concurrency levels."""

import argparse
import json
from pathlib import Path

from concurrency import load, measure, require
from long_waves import hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    top = load(folder / "matrix.json")[:10]
    baseline = load(folder / "concurrency.json")
    runs = load(folder / "long-wave-runs.json")
    require(len(runs) == 10 and set(runs) == {p["speed"] for p in top}, folder)
    require(
        baseline == [measure(p, r["run"]) for p, r in zip(top, baseline, strict=True)],
        folder,
    )
    expected = hashes()
    table = [measure(p, runs[p["speed"]], expected) for p in top]
    (folder / "long-concurrency.json").write_text(json.dumps(table, indent=2) + "\n")
    lines = [
        "# Long concurrency compared with short concurrency",
        "",
        "These are the same [ten profiles](concurrency.md) with the same four prose and code sources, seven waves and eight requests per load. Each long request has exactly 32,768 input and 2,048 output tokens. The short run used roughly 3,180 input and up to 512 output tokens. We extended the source excerpts and requested longer answers. The comparison combines these changes with the larger context allocation.",
        "",
        "Rates are aggregate tokens/s. Percentages compare with the short run at the same load. Decode starts at the first response text across the wave, so time spent processing later prompts can affect it. End-to-end includes all prompt processing. One C8 wave per workload gives no estimate of run-to-run variance.",
        "",
        "See the [long scores](long-concurrency.json) for latency, overlap and cache reporting. Rows follow single-request rank.",
    ]
    for label, metric in [
        ("Decode", "decode"),
        ("End-to-end", "end_to_end"),
        ("Median time to first text (seconds)", "median_ttft"),
    ]:
        lines.extend(
            [
                "",
                "## " + label,
                "",
                "| Configuration | C2 | C4 | C8 |",
                "|---|---:|---:|---:|",
            ]
        )
        for p, r, b in zip(top, table, baseline, strict=True):
            url = f"../../{p['engine']}/{r['run']}/waves/scores.jsonl"
            cells = [f"[{p['name']}]({url})"]
            for new, old in zip(r["levels"], b["levels"], strict=True):
                value = new[metric]
                cells.append(f"{value:.1f} ({value / old[metric] - 1:+.1%})")
            lines.append("| " + " | ".join(cells) + " |")
    (folder / "long-concurrency.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
