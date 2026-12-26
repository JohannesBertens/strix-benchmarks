"""Verify matching evidence and render a three-profile comparison."""

import argparse
import datetime
import json
import os
from pathlib import Path

from run import BOUNDED, COUNTS, LIMITS, bench, summarize

LABELS = ["Qwen4", "NemoChonk", "Muse-Glimmer"]
TASKS = ["IFEval strict", "HumanEval+", "GPQA Diamond", "MATH-500", "MMLU-Pro subset"]


def duration(seconds):
    return str(datetime.timedelta(seconds=round(seconds)))


def compare(paths, destination, bounded=False):
    reference = {}
    scores = []
    runs = []
    for path in paths:
        meta = json.loads((path / "run.json").read_text())
        if (
            meta["phases"]["quality"] != "complete"
            or meta["limits"] != (BOUNDED if bounded else LIMITS)
            or meta["counts"] != COUNTS
            or meta["temperature"] != 0
            or meta["concurrency"] != (2 if bounded else 1)
        ):
            raise ValueError(f"{path} incomplete or incompatible")
        phase = path / "quality"
        summary = json.loads((phase / "summary.json").read_text())
        for task, count in COUNTS.items():
            rows = bench.rows(phase / f"{task}.jsonl")
            ids = [(r["id"], r["prompt_sha256"]) for r in rows]
            if bounded:
                ids.sort()
                if any(r["usage"]["completion_tokens"] > BOUNDED[task] for r in rows):
                    raise ValueError(f"{path} output limit exceeded for {task}")
            if (
                len(rows) != count
                or len({i for i, _ in ids}) != count
                or reference.setdefault(task, ids) != ids
                or summarize(rows) != summary[task]
            ):
                raise ValueError(f"{path} inconsistent evidence for {task}")
        scores.append(summary)
        runs.append(meta)
    if len({r["fixtures"] for r in runs}) != 1 or [
        r.get("profile", "qwen4") for r in runs
    ] != ["qwen4", "nemochonk", "muse"]:
        raise ValueError("Check dataset hashes and profile order")
    if any(r["options"]["reasoning_effort"] != "low" for r in runs[1:]):
        raise ValueError("Both comparison runs require low reasoning effort")
    if bounded and (
        runs[0]["options"].get("reasoning_effort") != "low"
        or runs[0]["options"]["chat_template_kwargs"]["enable_thinking"] is not True
    ):
        raise ValueError("Qwen4 requires low reasoning")
    lines = [
        "# Local model quality on Strix Halo",
        "",
        "Each configuration answered the same 2,103 prompts once at temperature zero. The table shows correct answers and accuracy. Bold marks the highest observed score on each test.",
        "",
        "| Benchmark | Qwen4 | NemoChonk | Muse-Glimmer |",
        "|---|---:|---:|---:|",
    ]
    for task, label in zip(COUNTS, TASKS, strict=True):
        best = max(s[task]["correct"] for s in scores)
        values = []
        for s in scores:
            row = s[task]
            value = f"{row['correct']}/{COUNTS[task]} ({row['accuracy']:.2%})"
            values.append(f"**{value}**" if row["correct"] == best else value)
        lines.append("| " + label + " | " + " | ".join(values) + " |")
    for title, key in [
        (
            "Equal-weight mean",
            lambda s: f"{sum(x['accuracy'] for x in s.values()) / len(s):.2%}",
        ),
        ("Total correct", lambda s: str(sum(x["correct"] for x in s.values()))),
        ("Truncated", lambda s: str(sum(x["truncated"] for x in s.values()))),
    ]:
        lines.append("| " + title + " | " + " | ".join(key(s) for s in scores) + " |")
    lines.append(
        "| Wall time | "
        + " | ".join(
            duration(r["elapsed_seconds"] + r.get("previous_seconds", 0)) for r in runs
        )
        + " |"
    )
    lines.extend(["", "## Run evidence", ""])
    for label, path, meta in zip(LABELS, paths, runs, strict=True):
        link = os.path.relpath(path / "quality/summary.json", destination)
        lines.append(
            f"- [{label}]({link}) · {meta['model']} · {meta['engine']} {meta['version']} · {meta['mode']}"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "All models used low reasoning with two client slots and task-specific generation limits. Reasoning counts toward the limits. Truncated answers remain in the denominator. Tool Eval Bench is scored separately."
            if bounded
            else "Qwen4 requested thinking off. NemoChonk and Muse-Glimmer both used their lowest reasoning effort (low). The same token caps include reasoning. Truncated answers remain in the denominator. The comparison includes model, quantization, template and engine differences.",
            "",
            "IFEval uses strict prompt compliance. MMLU-Pro includes 50 fixed questions from each of 14 subjects. The mean gives each benchmark equal weight. Total correct gives each question equal weight. Wall time includes startup and grading."
            + (
                ""
                if bounded
                else " All requests were serial. No KLD measurements were taken."
            ),
            "",
            "## Truncated answers",
            "",
            "| Benchmark | Qwen4 | NemoChonk | Muse-Glimmer |",
            "|---|---:|---:|---:|",
        ]
    )
    for task, label in zip(COUNTS, TASKS, strict=True):
        lines.append(
            "| "
            + label
            + " | "
            + " | ".join(str(s[task]["truncated"]) for s in scores)
            + " |"
        )
    destination.mkdir(parents=True, exist_ok=True)
    with (destination / "quality.md").open("x") as f:
        f.write("\n".join(lines) + "\n")
    overview = []
    for label, path, meta, summary in zip(LABELS, paths, runs, scores, strict=True):
        overview.append(
            {
                "label": label,
                "source": (
                    path.resolve().relative_to(bench.ROOT) / "quality/summary.json"
                ).as_posix(),
                "elapsed": duration(
                    meta["elapsed_seconds"] + meta.get("previous_seconds", 0)
                ),
                "correct": [summary[k]["correct"] for k in COUNTS],
                "truncated": sum(summary[k]["truncated"] for k in COUNTS),
            }
        )
    with (destination / "quality.json").open("x") as f:
        json.dump(
            {"tasks": TASKS, "counts": list(COUNTS.values()), "runs": overview},
            f,
            indent=2,
        )
        f.write("\n")
    print("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=3)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    compare(args.paths, args.destination)
