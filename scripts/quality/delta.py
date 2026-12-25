"""Compare targeted full-context retries to their original captures."""

import argparse
import json
from pathlib import Path
from statistics import mean

from batching import metrics
from compare import LABELS, TASKS, duration
from run import CONTEXT, COUNTS, EFFORT, LIMITS, bench, summarize

BASELINE = Path("results/reference/20261223T160326Z/quality.json")


def read_run(path, profile, full):
    meta = json.loads((path / "run.json").read_text())
    if (
        meta["phases"]["quality"] != "complete"
        or meta.get("profile", "qwen4") != profile
        or (not full and meta["counts"] != COUNTS)
        or (full and meta.get("selection") != "incorrect_or_length")
        or meta["limits"] != ({"context": CONTEXT[profile]} if full else LIMITS)
        or meta["temperature"] != 0
        or meta["concurrency"] != (2 if full else 1)
        or (full and meta["options"]["reasoning_effort"] != EFFORT[profile])
    ):
        raise ValueError(f"Incompatible run {path}")
    folder = path / "quality"
    summary = json.loads((folder / "summary.json").read_text())
    data = {}
    for task in COUNTS:
        count = meta["counts"][task]
        rows = bench.rows(folder / f"{task}.jsonl")
        if (
            len(rows) != count
            or len({r["id"] for r in rows}) != count
            or summarize(rows) != summary[task]
        ):
            raise ValueError(f"Invalid evidence {path} {task}")
        data[task] = sorted(rows, key=lambda row: row["id"])
    return meta, data


def comparison(paths):
    baseline = json.loads(BASELINE.read_text())["runs"]
    results = []
    for label, profile, original, path in zip(
        LABELS, EFFORT, baseline, paths, strict=True
    ):
        base = Path(original["source"]).parents[1]
        before, old = read_run(base, profile, False)
        after, new = read_run(path, profile, True)
        if any(
            before.get(k) != after.get(k)
            for k in ("engine", "model", "mode", "version", "revision", "fixtures")
        ):
            raise ValueError(f"Configuration changed for {profile}")
        tasks = {}
        for task in COUNTS:
            selected = [
                r for r in old[task] if not r["correct"] or r["finish"] == "length"
            ]
            pairs = list(zip(selected, new[task], strict=True))
            if any(
                (a["id"], a["prompt_sha256"]) != (b["id"], b["prompt_sha256"])
                for a, b in pairs
            ):
                raise ValueError(f"Different prompts for {profile} {task}")
            tasks[task] = {
                "retried": len(pairs),
                "original_errors": sum(not a["correct"] for a, b in pairs),
                "before": mean(a["correct"] for a in old[task]),
                "after": (
                    len(old[task]) - len(pairs) + sum(b["correct"] for a, b in pairs)
                )
                / COUNTS[task],
                "gained": sum(not a["correct"] and b["correct"] for a, b in pairs),
                "lost": sum(a["correct"] and not b["correct"] for a, b in pairs),
                "truncated_before": sum(a["finish"] == "length" for a, b in pairs),
                "answer_room": sum(
                    (b["usage"].get("completion_tokens_details") or {}).get(
                        "reasoning_closed_by"
                    )
                    == "answer_room"
                    for a, b in pairs
                ),
                "truncated_after": sum(b["finish"] == "length" for a, b in pairs),
                "tokens_before": sum(a["usage"]["completion_tokens"] for a, b in pairs),
                "tokens_after": sum(b["usage"]["completion_tokens"] for a, b in pairs),
            }
        results.append(
            {
                "model": label,
                "effort": EFFORT[profile],
                "baseline": str(base),
                "capture": str(path),
                "elapsed": duration(
                    after["elapsed_seconds"] + after.get("previous_seconds", 0)
                ),
                "tasks": tasks,
                "batching": metrics(new),
                "before": mean(v["before"] for v in tasks.values()),
                "after": mean(v["after"] for v in tasks.values()),
            }
        )
    return results


def render(results):
    lines = [
        "# Maximum reasoning on baseline errors and truncated answers",
        "",
        "Every incorrect or length-limited baseline answer is replaced once. All other baseline answers are carried forward. The hybrid result is conditional on knowing the baseline grades and cannot estimate a full maximum-effort score. Scores show baseline → hybrid and the change in percentage points. The mean weights all five tests equally.",
        "",
        "| Test | Qwen4 | NemoChonk | Muse-Glimmer |",
        "|---|---:|---:|---:|",
    ]
    for task, name in [*zip(COUNTS, TASKS, strict=True), (None, "Mean")]:
        cells = []
        for model in results:
            record = model["tasks"][task] if task else model
            a, b = record["before"], record["after"]
            cells.append(f"{a:.2%} → {b:.2%} ({100 * (b - a):+.2f})")
        lines.append("| " + " | ".join([name, *cells]) + " |")
    lines.extend(
        [
            "",
            "| Model | Effort | Retries | Errors recovered | Newly wrong | Truncated before → after | Retry subset tokens before → after | Run time |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for model in results:

        def total(key, model=model):
            return sum(row[key] for row in model["tasks"].values())

        lines.append(
            f"| {model['model']} | {model['effort']} | {total('retried')} | {total('gained')} / {total('original_errors')} | {total('lost')} | {total('truncated_before')} → {total('truncated_after')} | {total('tokens_before'):,} → {total('tokens_after'):,} | {model['elapsed']} |"
        )
    lines.extend(
        [
            "",
            "The baseline requested thinking off for Qwen4 and low effort for the others. Effort, output limits and request concurrency changed. The new batch allows two requests at once. The baseline uses one. Reused serial answers count toward the new score. The new runs allow the remaining context, including reasoning. Any context-limited responses count in the denominator.",
        ]
    )
    lines.extend(
        [
            "",
            "## Continuous batching",
            "",
            "Calibration uses three distinct solo prompts for each retry set with at least 20 outstanding cases. The throughput ratio compares the observed batched time with the time implied by that task’s solo rate for the same token volume. Different prompt lengths, drafting behavior and long tails affect this estimate. Overlap is measured at the client. Reused answers do not enter the timing sample.",
            "",
        ]
    )
    reserved = sum(
        t["answer_room"] for model in results for t in model["tasks"].values()
    )
    lines.extend(
        [
            f"The server reported {reserved} reasoning traces closed to reserve answer space. A response that finished normally after this intervention is counted separately from a length finish.",
            "",
        ]
    )
    for model in results:
        info = model["batching"]
        batch = info["overall"]["batch"]
        ratio = info["matched_task_ratio"]
        lines.append(
            f"- {model['model']} reached {batch['peak']} simultaneous requests, with two outstanding for {batch['paired_fraction']:.1%} of active batch time. Throughput was {batch['tokens_per_second']:.1f} output tokens/s. Estimated throughput ratio was {ratio:.2f}×."
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=3)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    results = comparison(args.paths)
    report = render(results)
    args.destination.mkdir(parents=True, exist_ok=True)
    for ext, text in [("json", json.dumps(results, indent=2) + "\n"), ("md", report)]:
        with (args.destination / f"quality-delta.{ext}").open("x") as f:
            f.write(text)
    print(report)
