"""Rebuild the top-ten C2/C4/C8 comparison from saved client streams."""

import argparse
import json
from pathlib import Path

from benchmark import rows
from matrix import load, require
from scores import score


def measure(profile, run, hashes=None):
    base = Path("results", profile["engine"])
    directory = base / run
    meta = load(directory / "run.json")
    original = load(base / profile["speed"] / "run.json")
    options = dict(original["options"], WAVE_MAX="8")
    if hashes is not None:
        options["WAVE_PROFILE"] = "32k"
    require(
        not meta["attached"]
        and meta["phases"]["waves"] == "complete"
        and all(
            meta[k] == original[k] == profile[k] for k in ("engine", "mode", "version")
        )
        and meta["options"] == options,
        directory,
    )
    raw = directory / "waves/waves.jsonl"
    waves = rows(raw)
    require([w["wave"] for w in waves] == list("ABCDEFG"), raw)
    for w in waves:
        requests = w["requests"]
        if hashes is not None:
            from long_waves import INPUT, OUTPUT

            for r in requests:
                key = w["wave"] + str(r["lane"])
                require(
                    r["prompt_sha256"] == hashes[key]
                    and r["input"] == INPUT
                    and r["output"] == OUTPUT,
                    raw,
                )
        peak = max(
            sum(s["first"] <= r["first"] <= s["last"] for s in requests)
            for r in requests
        )
        require(
            w["engine"] == profile["engine"]
            and w["mode"] == profile["mode"]
            and w["concurrency"] == len(requests)
            and w["peak_overlap"] == peak,
            raw,
        )
    levels = list(score(raw))
    require(levels == rows(directory / "waves/scores.jsonl"), directory)
    require([s["concurrency"] for s in levels] == [2, 4, 8], raw)
    return {
        "name": profile["name"],
        "speed": profile["speed"],
        "run": run,
        "levels": levels,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    top = sorted(load(folder / "matrix.json"), key=lambda p: -p["rates"]["decode"])[:10]
    runs = load(folder / "wave-runs.json")
    require(len(runs) == 10 and set(runs) == {p["speed"] for p in top}, folder)
    table = [measure(p, runs[p["speed"]]) for p in top]
    (folder / "concurrency.json").write_text(json.dumps(table, indent=2) + "\n")
    lines = [
        "# Concurrency through eight clients",
        "",
        "Rows follow [single-request rank](report.md). Each cell gives aggregate decode in tokens/s and the minimum peak number of overlapping response streams. Each load uses the same four fixtures for eight requests of up to 512 tokens each. C2 runs four waves, C4 runs two and C8 runs one. A single C8 wave cannot establish the significance of small differences.",
        "",
        "Links open the scored captures. The [full table](concurrency.json) includes end-to-end throughput, median time to first text and prompt cache reporting. Unknown cache counts stay separate from confirmed hits.",
        "",
        "| Profile | C2 | C4 | C8 | Cache hits / unknown (of 24) |",
        "|---|---:|---:|---:|---:|",
    ]
    for p, r in zip(top, table):
        url = f"../../{p['engine']}/{r['run']}/waves/scores.jsonl"
        cells = [f"[{p['name']}]({url})"]
        levels = r["levels"]
        for s in levels:
            cells.append(
                f"{s['decode']:.1f} ({s['min_peak_overlap']}/{s['concurrency']})"
            )
        cells.append(
            " / ".join(
                str(sum(s[k] for s in levels))
                for k in ("cached_requests", "cache_unreported")
            )
        )
        lines.append("| " + " | ".join(cells) + " |")
    (folder / "concurrency.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
