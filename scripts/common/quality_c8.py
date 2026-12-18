"""Rebuild the high-quality C8 comparison and its independent BF16 checks."""

import argparse
import json
from pathlib import Path

from long_waves import hashes
from matrix import assemble, load, require
from repeat_c8 import WORKLOADS, aggregate, display


def build(folder):
    refs = load(folder / "quality-c8-runs.json")
    first = load(folder / "matrix.json")
    profiles = [p for p in first if p["speed"] in refs]
    require(len(profiles) == len(refs) == 5, folder)
    require(not set(refs).intersection(p["speed"] for p in first[:10]), folder)
    results = {k: [] for k in WORKLOADS}
    expected = {k: hashes(w) if w else None for k, (_, w, _) in WORKLOADS.items()}
    seen = set()
    targets = {}
    for p in profiles:
        ref = refs[p["speed"]]
        kld = ref["kld"]
        require(kld != p["kld"] and targets.setdefault(p["kld"], kld) == kld, ref)
        checked = assemble(
            {k: p[k] for k in ("engine", "name", "speed")} | {"kld": kld}
        )
        require(
            checked["quality_mode"] == "ar" and checked["quality"]["protocol"] == "v2",
            ref,
        )
        for key, (_, workload, _) in WORKLOADS.items():
            runs = ref[key]
            require(not seen.intersection(runs), ref)
            seen.update(runs)
            row = aggregate(p, runs, expected[key], workload)
            row.update(kld=kld, quality=checked["quality"])
            results[key].append(row)
    require(len(set(targets.values())) == len(targets) == 4, folder)
    return results


def report(folder, results):
    lines = [
        "# Eight clients on five lower-divergence profiles",
        "",
        "The selection covers Gufo’s two fastest Q8 configurations in the [original matrix](report.md), both Ciru CROWN modes and CiruHalo Ultra MTP. These five extend the [speed shortlist](repeatability.md). Each workload uses three independent launches per profile. Each launch runs four C2 waves and two C4 waves before one C8 wave.",
        "",
        "Each fresh KL v2 capture compares 10,240 teacher-forced positions across 20 windows with Transformers BF16. CROWN shares its AR target between two modes. KL describes the target, while speed comes from the speculative server. The [full results](quality-c8.json) include all three concurrency levels, cache reports and latency.",
    ]
    for key, (title, _, _) in WORKLOADS.items():
        lines.extend(
            [
                "",
                "## " + title,
                "",
                "Rates show the median and range in tokens/s. Overlap is the lowest peak across three C8 waves. Hits and missing counts cover 24 requests.",
                "",
                "| Profile | KL v2 | Decode | End-to-end | Overlap | Hits / unknown | Runs |",
                "|---|---:|---:|---:|---:|---:|---|",
            ]
        )
        for row in sorted(results[key], key=lambda r: -r["levels"][2]["decode"]):
            s = row["levels"][2]
            base = f"../../{row['engine']}/"
            cells = [
                row["name"],
                f"[{row['quality']['mean']:.6f}]({base}{row['kld']}/kld/scores.json)",
                display(s["decode_runs"]),
                display(s["end_to_end_runs"]),
                f"{s['min_peak_overlap']}/8",
                f"{s['cached_requests']} / {s['cache_unreported']}",
                " · ".join(
                    f"[{i}]({base}{run}/waves/scores.jsonl)"
                    for i, run in enumerate(row["runs"], 1)
                ),
            ]
            lines.append("| " + " | ".join(cells) + " |")
    (folder / "quality-c8.json").write_text(json.dumps(results, indent=2) + "\n")
    (folder / "quality-c8.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    report(folder, build(folder))
