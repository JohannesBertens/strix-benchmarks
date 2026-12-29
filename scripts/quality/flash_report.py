"""Check Flash accuracy against the earlier bounded prompts and index the responses."""

import argparse
import json
import os
from pathlib import Path

from batching import metrics
from compare import TASKS, duration
from flash_tools import CONFIGS
from ledger import write_index
from light_study import select, strata
from run import BOUNDED, CACHE, COUNTS, bench, digest, load, summarize

PROFILES = {
    "halogen": ("Qwen3.8 Flash-Next", 1),
    "fitq2": ("Hy4.1 Flash", 2),
    "masterclass": ("Mistral 5 Flash", 1),
}
REFERENCE = Path("results/reference/20261225T215937Z/quality.json")


def prompts(rows):
    return sorted((r["id"], r["prompt_sha256"]) for r in rows)


def validate(path, profile, reference, selection=None):
    label, clients = ("DeepSeek V4.1 Flash", 1) if profile == "htr-155" else PROFILES[profile]
    family, _, effort = CONFIGS[profile]
    meta = json.loads((path / "run.json").read_text())
    folder = Path("results") / family
    speed = max(
        json.loads((folder / "speed.json").read_text()), key=lambda x: x["decode"]
    )
    source = folder / profile / speed["run"]
    config = json.loads((source / "run.json").read_text())
    light = meta.get("selection") == "strix-light-v1/0"
    counts = COUNTS
    if light:
        if not selection or meta["selection_sha256"] != digest(
            json.dumps(selection, sort_keys=True)
        ):
            raise ValueError(f"Unknown sample for {profile}")
        counts = {k: len(v) for k, v in selection.items()}
    expected = {
        "profile": profile,
        "speed_source": str(source),
        "concurrency": clients,
        "temperature": 0,
        "options": {"reasoning_effort": effort},
        "limits": BOUNDED,
        "counts": counts,
        "phases": {"quality": "complete"},
        "fixtures": json.loads((reference.parent / "run.json").read_text())["fixtures"],
    }
    if speed["profile"] != profile or any(meta[k] != v for k, v in expected.items()):
        raise ValueError(f"Incompatible run {path}")
    for k in (
        "engine",
        "model",
        "mode",
        "version",
        "digest",
        "binary_sha256",
        "wheel_sha256",
        "sources",
    ):
        if meta.get(k) != config.get(k):
            raise ValueError(f"Unexpected {k} in {path}")
    phase = path / "quality"
    summary = json.loads((phase / "summary.json").read_text())
    data = {}
    matched = {}
    for task, count in counts.items():
        ref = bench.rows(reference / f"{task}.jsonl")
        if light:
            ref = [r for r in ref if r["id"] in selection[task]]
        rows = data[task] = bench.rows(phase / f"{task}.jsonl")
        if (
            len(rows) != count
            or len({r["id"] for r in rows}) != count
            or prompts(rows) != prompts(ref)
            or summarize(rows) != summary[task]
            or any(
                r["usage"]["completion_tokens"] > BOUNDED[task]
                or r["origin"]["effort"] != effort
                or r["origin"]["limits"] != BOUNDED
                or r["clients"] > clients
                for r in rows
            )
        ):
            raise ValueError(f"Invalid {task} evidence in {path}")
        matched[task] = (
            summarize([r for r in rows if r["id"] in selection[task]])
            if selection
            else summary[task]
        )
        if selection and matched[task]["completed"] != len(selection[task]):
            raise ValueError("Incomplete matched set")
    if metrics(data) != json.loads((phase / "batching.json").read_text()):
        raise ValueError(f"Invalid overlap data in {path}")
    return {
        "label": label,
        "source": (phase.resolve().relative_to(bench.ROOT) / "summary.json").as_posix(),
        "capture_count": sum(counts.values()),
        "elapsed": duration(meta["elapsed_seconds"] + meta.get("previous_seconds", 0)),
        "correct": [matched[k]["correct"] for k in COUNTS],
        "truncated": sum(matched[k]["truncated"] for k in COUNTS),
        "effort": effort,
        "clients": clients,
    }


def rescore_baseline(model, reference, selection):
    phase = Path(model["source"]).parent
    meta = json.loads((phase.parent / "run.json").read_text())
    if meta["limits"] != BOUNDED or meta["phases"] != {"quality": "complete"}:
        raise ValueError(f"Unexpected reference settings for {phase}")
    correct = []
    truncated = 0
    for task, ids in selection.items():
        rows = bench.rows(phase / f"{task}.jsonl")
        if prompts(rows) != prompts(bench.rows(reference / f"{task}.jsonl")):
            raise ValueError(f"Unmatched reference prompts for {phase}")
        selected = [r for r in rows if r["id"] in ids]
        if len(selected) != len(ids):
            raise ValueError(f"Incomplete sample for {phase}")
        correct.append(sum(r["correct"] for r in selected))
        truncated += sum(r["finish"] == "length" for r in selected)
    return {
        **model,
        "correct": correct,
        "truncated": truncated,
        "capture_count": sum(COUNTS.values()),
        "clients": meta["concurrency"],
        "effort": meta["options"]["reasoning_effort"],
    }


def export(paths, destination):
    baseline = json.loads(REFERENCE.read_text())["runs"]
    reference = Path(baseline[0]["source"]).parent
    light = any(
        json.loads((p / "run.json").read_text()).get("selection") for p in paths
    )
    selection = select(strata(load(), CACHE)) if light else None
    counts = [len(selection[k]) if selection else COUNTS[k] for k in COUNTS]
    profiles = PROFILES
    if len(paths) == 1:
        profiles = [json.loads((paths[0] / "run.json").read_text())["profile"]]
    runs = [
        validate(p, profile, reference, selection)
        for p, profile in zip(paths, profiles, strict=True)
    ]
    payload = {"tasks": TASKS, "counts": counts, "runs": runs}
    if light:
        payload["selection"] = "strix-light-v1/0"
        payload["full_runs"] = [
            validate(p, profile, reference)
            for p, profile, row in zip(paths, profiles, runs, strict=True)
            if row["capture_count"] == sum(COUNTS.values())
        ]
        runs.extend(rescore_baseline(m, reference, selection) for m in baseline)
    lines = [
        "# Matched 250-prompt screen"
        if light
        else "# Flash task accuracy on Strix Halo",
        "",
        (
            "Scores cover the same fixed 250 prompts. For full captures, only the matching IDs count. "
            "Elapsed time includes every prompt in the source capture. This sample is for screening. "
            if light
            else "Each configuration answered the same 2,103 prompts as the December 25 bounded suite. "
        )
        + "Reasoning tokens count toward each task limit. Scores include truncated responses. "
        "The mean weights the five benchmarks equally. Tool use is scored separately.",
        "",
        "| Benchmark | " + " | ".join(r["label"] for r in runs) + " |",
        "|---|" + "---:|" * len(runs),
    ]
    for i, (name, count) in enumerate(zip(TASKS, counts, strict=True)):
        values = [
            f"{r['correct'][i]}/{count} ({r['correct'][i] / count:.2%})" for r in runs
        ]
        lines.append("| " + name + " | " + " | ".join(values) + " |")
    means = [
        sum(n / c for n, c in zip(r["correct"], counts, strict=True)) / len(COUNTS)
        for r in runs
    ]
    lines.append("| Mean | " + " | ".join(f"{m:.2%}" for m in means) + " |")
    for title, key in [
        ("Truncated", "truncated"),
        ("Effort", "effort"),
        ("Clients", "clients"),
        ("Source prompts", "capture_count"),
        ("Source elapsed", "elapsed"),
    ]:
        lines.append(
            "| " + title + " | " + " | ".join(str(r[key]) for r in runs) + " |"
        )
    if any(sum(json.loads((p / "run.json").read_text()).get("reused", {}).values()) for p in paths):
        lines.append("\nElapsed time covers this run and its retries. Reused answers retain their original timing in the capture records.")
    lines += ["", "## Evidence", ""]
    for r in runs:
        lines.append(f"- [{r['label']}]({os.path.relpath(r['source'], destination)})")
    destination.mkdir(parents=True, exist_ok=True)
    for name, text in [
        ("quality.json", json.dumps(payload, indent=2)),
        ("quality.md", "\n".join(lines)),
    ]:
        with (destination / name).open("x") as f:
            print(text, file=f)
    if selection:
        with (destination / "sample.json").open("x") as f:
            print(json.dumps(selection, indent=2), file=f)
    write_index(destination / "answers.jsonl", paths)
    print("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    export(args.paths, args.destination)
