"""Recompute the original, short control and 32K concurrency tables."""

import argparse
import json
from pathlib import Path
from statistics import median

from concurrency import load, measure, require
from long_waves import hashes

METRICS = (
    ("Decode (tokens/s)", "decode"),
    ("End-to-end (tokens/s)", "end_to_end"),
    ("Median time to first text (seconds)", "median_ttft"),
)


def capture(folder, top, label, workload):
    runs = load(folder / f"{label}-wave-runs.json")
    require(len(runs) == 10 and set(runs) == {p["speed"] for p in top}, folder)
    expected = hashes(workload)
    table = [measure(p, runs[p["speed"]], expected, workload) for p in top]
    (folder / f"{label}-concurrency.json").write_text(
        json.dumps(table, indent=2) + "\n"
    )
    return table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    top = load(folder / "matrix.json")[:10]
    baseline = load(folder / "concurrency.json")
    require(
        baseline == [measure(p, r["run"]) for p, r in zip(top, baseline, strict=True)],
        folder,
    )
    table = capture(folder, top, "long", "32k")
    control = capture(folder, top, "control", "control")
    lines = [
        "# Concurrency with 32,768 input and 2,048 output tokens",
        "",
        "These are the [same ten configurations](concurrency.md) with seven waves per workload. C2 runs four waves, C4 runs two and C8 runs one. Each level measures eight requests. A single C8 wave cannot establish the significance of small differences.",
        "",
        "The original short workload used chat-formatted prompts of about 3,182 tokens and allowed early stops before 512 output tokens. Long chat pilots stopped early even when asked for extensive answers. To hold output length fixed, the [long run](long-concurrency.json) and [short control](control-concurrency.json) both continue raw engineering notes and C++ source. The control uses the same server allocation and the last part of each excerpt, with exactly 3,182 input and 512 output tokens. Repetition in these sources can favor speculative decoding.",
        "",
        "Each cell reports the long result, then its percentage change versus the short raw control and versus the original chat workload, in that order. The first comparison measures the combined effect of longer input and output. The second also changes the task. Decode starts at the first response text in each wave, so later prompt processing can affect it. End-to-end includes all prompt processing.",
    ]
    for label, metric in METRICS:
        lines.extend(
            [
                "",
                "## " + label,
                "",
                "| Configuration | C2 | C4 | C8 |",
                "|---|---:|---:|---:|",
            ]
        )
        deltas = [[], [], []]
        for p, r, c, b in zip(top, table, control, baseline, strict=True):
            url = f"../../{p['engine']}/{r['run']}/waves/scores.jsonl"
            cells = [f"[{p['name']}]({url})"]
            for i, (new, short, old) in enumerate(
                zip(r["levels"], c["levels"], b["levels"], strict=True)
            ):
                value = new[metric]
                change = value / short[metric] - 1
                historical = value / old[metric] - 1
                deltas[i].append((change, historical))
                cells.append(f"{value:.2f} ({change:+.1%} / {historical:+.1%})")
            lines.append("| " + " | ".join(cells) + " |")
        cells = ["Median paired change"]
        for level in deltas:
            a, b = zip(*level, strict=True)
            cells.append(f"{median(a):+.1%} / {median(b):+.1%}")
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(
        [
            "",
            "## Minimum peak stream overlap and cache reporting",
            "",
            "| Profile | Workload | C2 | C4 | C8 | Cache hits / unknown (of 24) |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for p, r, c in zip(top, table, control, strict=True):
        for name, row in (("32K", r), ("Control", c)):
            url = f"../../{p['engine']}/{row['run']}/waves/scores.jsonl"
            cells = [p["name"], f"[{name}]({url})"]
            cells.extend(
                f"{s['min_peak_overlap']}/{s['concurrency']}" for s in row["levels"]
            )
            cells.append(
                " / ".join(
                    str(sum(s[k] for s in row["levels"]))
                    for k in ("cached_requests", "cache_unreported")
                )
            )
            lines.append("| " + " | ".join(cells) + " |")
    (folder / "long-concurrency.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
