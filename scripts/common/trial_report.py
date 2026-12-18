"""Rebuild finalist metrics from immutable request and memory samples."""

import argparse
import hashlib
import json
from pathlib import Path
from statistics import median

from benchmark import rows
from matrix import load, require
from trial_inputs import SIZES, TASKS, coding, grade
from trials import percentile, summarize


def describe(batches):
    requests = [r for b in batches for r in b["requests"]]
    seconds = sum(b["elapsed"] for b in batches)
    output = sum(r["output_tokens"] for r in requests)
    decode_seconds = sum(
        max(r["last"] for r in b["requests"]) - min(r["first"] for r in b["requests"])
        for b in batches
    )
    return {
        "requests": len(requests),
        "output_tokens": output,
        "duration": seconds,
        "decode": (output - len(requests)) / decode_seconds,
        "end_to_end": output / seconds,
        "peak": min(b["peak"] for b in batches),
        "ttft": median(r["ttft"] for r in requests),
        "p95_ttft": percentile([r["ttft"] for r in requests], 0.95),
        "p95": percentile([r["wall_s"] for r in requests], 0.95),
        "p99": percentile([r["wall_s"] for r in requests], 0.99),
        "hits": sum(bool(r.get("cached")) for r in requests),
        "unknown": sum(r.get("cached") is None for r in requests),
        "cached_tokens": sum(r.get("cached") or 0 for r in requests),
    }


def inspect(profile, phase, stamp):
    directory = Path("results", profile["engine"], stamp)
    meta = load(directory / "run.json")
    original = load(directory.parent / profile["speed"] / "run.json")
    require(
        meta["phases"] == {phase: "complete"}
        and not meta["attached"]
        and meta["options"] == original["options"]
        and all(meta[k] == profile[k] for k in ("engine", "version", "mode")),
        directory,
    )
    folder = directory / phase
    warm, *batches = rows(folder / "batches.jsonl")
    require(warm["batch"] == "warmup" and batches, folder)
    grouped = {}
    ids = {}
    for b in batches:
        reqs = b["requests"]
        require(all(b[k] == v for k, v in summarize(reqs).items()), folder)
        key = b["batch"]
        grouped.setdefault(key, []).append(b)
        for r in reqs:
            require(
                r["start"] < r["first"] < r["last"] <= r["end"] and not r.get("error"),
                folder,
            )
            if phase not in ("reuse", "reuse64"):
                require(not r.get("cached"), folder)
            if phase == "coding":
                i = r["lane"]
                require(
                    r["passed"] == grade(i, r["text"])
                    and r["sha256"] == hashlib.sha256(coding(i).encode()).hexdigest(),
                    folder,
                )
            else:
                size, limit = {
                    "soak": (4, 512),
                    "reuse": (16, 256),
                    "reuse64": (64, 256),
                }.get(phase, (key, 2048))
                require(
                    r["input_tokens"] == int(size) * 1024
                    and r["output_tokens"] == limit,
                    folder,
                )
            ids.setdefault(key, []).append(r["sha256"])
    samples = rows(folder / "memory.jsonl")
    require(len(samples) > 0, folder)
    result = {
        "run": stamp,
        "peak_gtt_gib": max(s["gtt_used"] for s in samples) / 2**30,
        "min_available_gib": min(s["MemAvailable"] for s in samples) / 2**30,
        "hashes": ids,
        "groups": {},
    }
    if phase == "soak":
        require(
            len(batches) >= 10 and sum(b["elapsed"] for b in batches) >= 295, folder
        )
        grouped = {"all": batches, "first": batches[:3], "last": batches[-3:]}
    if phase in ("reuse", "reuse64"):
        require(
            list(grouped) == ["cold", "repeat1", "repeat2"]
            and ids["cold"] == ids["repeat1"] == ids["repeat2"],
            folder,
        )
    if phase == "coding":
        require(list(grouped) == ["C1", "C8"] and ids["C1"] == ids["C8"], folder)
    if phase in ("scale1", "scale8"):
        sizes = (
            SIZES[:4] if phase == "scale8" and profile["engine"] == "halogen" else SIZES
        )
        require(list(grouped) == list(map(str, sizes)), folder)
    for key, group in grouped.items():
        stats = describe(group)
        count = 1 if key == "C1" or phase == "scale1" else 8
        require(all(len(b["requests"]) == count for b in group), folder)
        if phase != "soak":
            require(stats["requests"] == (4 if phase == "scale1" else 8), folder)
        if phase == "coding":
            reqs = [r for b in group for r in b["requests"]]
            require([r["lane"] for r in reqs] == list(range(len(TASKS))), folder)
            stats["passed"] = [r["passed"] for r in reqs]
        result["groups"][key] = stats
    return result


def build(folder):
    top = load(folder / "matrix.json")[:10]
    refs = load(folder / "trial-runs.json")
    table = []
    seen = {}
    for p in top:
        if p["speed"] not in refs:
            continue
        row = {k: p[k] for k in ("name", "speed", "engine")}
        for phase, stamp in refs[p["speed"]].items():
            data = inspect(p, phase, stamp)
            ids = data.pop("hashes")
            for key, hashes in ids.items():
                group = (phase, key if phase != "soak" else "all")
                require(seen.setdefault(group, hashes) == hashes, stamp)
            row[phase] = data
        require(
            set(refs[p["speed"]])
            == {"coding", "scale1", "scale8", "soak", "reuse", "reuse64"},
            folder,
        )
        table.append(row)
    require(len(table) == 5, folder)
    for size in SIZES:
        require(seen["scale1", str(size)] == seen["scale8", str(size)][:4], folder)
    require(seen["scale8", "4"] == seen["soak", "all"], folder)
    require(seen["scale8", "16"] == seen["reuse", "cold"], folder)
    require(seen["scale8", "64"] == seen["reuse64", "cold"], folder)
    return table


def report(folder, table):
    lines = [
        "# Finalist workload checks",
        "",
        "Five profiles selected before testing. Rates are aggregate tokens/s. C1 is sequential and C8 offers eight simultaneous requests. Overlap counts streams from first to last response text. Decode excludes the first token of each request and spans the earliest first text to the latest last text per batch. End-to-end includes prefill. The [machine-readable results](trials.json) include cache counts, latency and system-wide memory samples. Each profile links to its requests.",
        "",
        "## Engineering tasks",
        "",
        "Eight [repository tasks](../../../data/engineering.json) cover three one-line edits, three debugging questions and two proposed tool calls. Each ran once at C1 and once at C8. The grader parses JSON and checks patch syntax trees or exact structured answers. It never executes model output. A failed check can mean a formatting error. A valid alternative outside the prescribed syntax can fail. The sample is too small to rank general coding ability.",
        "",
        "| Profile | C1 pass | C8 pass | C1 / C8 end-to-end | C1 / C8 median first text (s) | C8 overlap |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    def link(row, phase):
        return f"[{row['name']}](../../{row['engine']}/{row[phase]['run']}/{phase}/batches.jsonl)"

    for r in table:
        a, b = r["coding"]["groups"].values()
        lines.append(
            f"| {link(r, 'coding')} | {sum(a['passed'])}/8 | {sum(b['passed'])}/8 | {a['end_to_end']:.1f} / {b['end_to_end']:.1f} | {a['ttft']:.2f} / {b['ttft']:.2f} | {b['peak']}/8 |"
        )
    for phase in ("scale1", "scale8"):
        lines.extend(
            [
                "",
                "## Context scaling at C" + phase[-1],
                "",
                "Input sizes are in Ki tokens. Each cell gives decode / end-to-end rates and peak overlap. Each request continues the same source endpoint for 2,048 tokens. Larger inputs repeat earlier source material. C1 uses four prompts and C8 repeats them across eight lanes. A dash means unmeasured. Halogen’s shared 1,048,576-token pool cannot hold eight 128K inputs plus outputs.",
                "",
                "| Profile | 4K | 16K | 32K | 64K | 128K | 256K |",
                "|---|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for r in table:
            cells = [link(r, phase)]
            for size in SIZES:
                x = r[phase]["groups"].get(str(size))
                cells.append(
                    f"{x['decode']:.1f} / {x['end_to_end']:.1f} ({x['peak']})"
                    if x
                    else "—"
                )
            lines.append("| " + " | ".join(cells) + " |")
    lines.extend(
        [
            "",
            "## Sustained C8",
            "",
            "Back-to-back waves for at least five minutes, 4,096 input and 512 output tokens each. First and last rates pool three waves. Latencies are nearest-rank request times in seconds. Peak GTT and minimum available RAM are system-wide GiB sampled once per second after startup. They include other activity.",
            "",
            "| Profile | Requests | Seconds | End-to-end | First / last | p95 / p99 | Peak GTT | Min available | Min overlap |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in table:
        a = r["soak"]
        x = a["groups"]["all"]
        first = a["groups"]["first"]
        last = a["groups"]["last"]
        lines.append(
            f"| {link(r, 'soak')} | {x['requests']} | {x['duration']:.0f} | {x['end_to_end']:.1f} | {first['end_to_end']:.1f} / {last['end_to_end']:.1f} | {x['p95']:.2f} / {x['p99']:.2f} | {a['peak_gtt_gib']:.1f} | {a['min_available_gib']:.1f} | {x['peak']}/8 |"
        )
    for phase, size in (("reuse", 16), ("reuse64", 64)):
        lines.extend(
            [
                "",
                f"## Prompt reuse at C8 with {size}K inputs",
                "",
                f"Three identical batches with caching requested, each with {size * 1024:,} input and 256 output tokens per request. Each cell gives median first text in seconds, then confirmed cache hits / unknown counts / peak overlap out of eight. Latency alone cannot confirm reuse.",
                "",
                "| Profile | Cold | Repeat 1 | Repeat 2 |",
                "|---|---:|---:|---:|",
            ]
        )
        for r in table:
            cells = [link(r, phase)]
            for x in r[phase]["groups"].values():
                cells.append(
                    f"{x['ttft']:.2f} ({x['hits']} / {x['unknown']} / {x['peak']})"
                )
            lines.append("| " + " | ".join(cells) + " |")
    (folder / "trials.md").write_text("\n".join(lines) + "\n")
    (folder / "trials.json").write_text(json.dumps(table, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    report(folder, build(folder))
