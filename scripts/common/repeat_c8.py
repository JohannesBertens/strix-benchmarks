"""Recompute C8 rates from three independent seven-wave launches per profile."""

import argparse
import json
from pathlib import Path
from statistics import median

from concurrency import load, measure, require
from long_waves import hashes

WORKLOADS = {
    "long": ("32,768 in / 2,048 out", "32k", "long-"),
    "control": ("3,182 in / 512 out", "control", "control-"),
    "chat": ("Original short chat", None, ""),
}
METRICS = ("decode", "end_to_end", "median_ttft")


def aggregate(profile, runs, expected, workload):
    require(len(set(runs)) == len(runs) == 3, runs)
    captures = [measure(profile, stamp, expected, workload) for stamp in runs]
    result = {
        "name": profile["name"],
        "engine": profile["engine"],
        "speed": profile["speed"],
        "runs": runs,
        "levels": [],
    }
    for scores in zip(*(c["levels"] for c in captures), strict=True):
        level = {
            "concurrency": scores[0]["concurrency"],
            "min_peak_overlap": min(s["min_peak_overlap"] for s in scores),
        }
        for key in ("output", "cached_requests", "cache_unreported"):
            level[key] = sum(s[key] for s in scores)
        for metric in METRICS:
            values = [s[metric] for s in scores]
            level[metric] = median(values)
            level[metric + "_runs"] = values
        result["levels"].append(level)
    return result


def display(values):
    return f"{median(values):.2f} ({min(values):.2f}–{max(values):.2f})"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    top = load(folder / "matrix.json")[:10]
    repeats = load(folder / "c8-repeats.json")
    lines = [
        "# Eight-client repeatability",
        "",
        "These are the ten fastest single-request profiles. Each result shows the median and observed range of three C8 waves from separate server launches. Every launch replays the same four C2 and two C4 waves first. The original run counts once, followed by two fresh passes in opposite profile order. The ranges describe three observations and are not confidence intervals.",
        "",
        "Decode starts at first text across the wave. End-to-end includes all prompt processing. First text is the median across eight clients per wave. Overlap is the lowest peak number of simultaneous streams across launches. Cache columns count hits and missing reports across the 24 C8 requests. See [individual scores](repeatability.json) and [workload definitions](long-concurrency.md).",
    ]
    results = {}
    seen = set()
    for key, (title, workload, prefix) in WORKLOADS.items():
        first = load(folder / (prefix + "wave-runs.json"))
        expected = hashes(workload) if workload else None
        table = []
        for profile in top:
            speed = profile["speed"]
            runs = [first[speed], *repeats[key][speed]]
            require(not seen.intersection(runs), runs)
            seen.update(runs)
            table.append(aggregate(profile, runs, expected, workload))
        table.sort(key=lambda r: -r["levels"][2]["decode"])
        results[key] = table
        lines.extend(
            [
                "",
                "## " + title,
                "",
                "| Profile | Decode tok/s | End-to-end tok/s | First text (s) | Overlap | Hits / unknown | Runs |",
                "|---|---:|---:|---:|---:|---:|---|",
            ]
        )
        for row in table:
            c8 = row["levels"][2]
            cells = [row["name"], *(display(c8[m + "_runs"]) for m in METRICS)]
            cells.append(f"{c8['min_peak_overlap']}/8")
            cells.append(f"{c8['cached_requests']} / {c8['cache_unreported']}")
            cells.append(
                " · ".join(
                    f"[{i}](../../{row['engine']}/{run}/waves/scores.jsonl)"
                    for i, run in enumerate(row["runs"], 1)
                )
            )
            lines.append("| " + " | ".join(cells) + " |")
    (folder / "repeatability.json").write_text(json.dumps(results, indent=2) + "\n")
    (folder / "repeatability.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
