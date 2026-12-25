"""Rebuild the stopped December 25 report from public graded records."""

import json
from pathlib import Path
from statistics import mean, median

from compare import TASKS, duration
from paired import stats
from run import COUNTS, bench

DEST = Path("results/reference/20261224T211733Z")
RUNS = [
    ("Qwen4 · off", Path("results/crucible/20261224T211733.676825Z")),
    ("NemoChonk · low", Path("results/nemochonk/loom-q4/20261224T224333.526982Z")),
    (
        "Muse-Glimmer · low",
        Path("results/muse-glimmer-1.5/libosmos/20261225T015728.847926Z"),
    ),
    ("Qwen4 · low", Path("results/crucible/20261225T050404.116517Z")),
    ("NemoChonk · low", Path("results/nemochonk/loom-q4/20261225T151614.448334Z")),
]


def main():
    report = [
        "# December 25 quality results",
        "",
        "**Stopped before completion.** All three capped baselines and Qwen4 low with full context finished. NemoChonk low with full context stopped during IFEval with two requests outstanding. Muse-Glimmer low with full context and Tool Eval Bench never started. These results are archived on GitHub only. The [separate xhigh experiment](../20261224T152704Z/README.md) was also incomplete.",
        "",
        "The capped baseline allowed 2,048 or 4,096 generated tokens by task. Full context removes those caps and the generation timeout. Engine limits still apply. The mean gives each benchmark equal weight.",
        "",
        "| Configuration | Budget | Scored | Mean | Length finishes | Wall time |",
        "|---|---|---:|---:|---:|---:|",
    ]
    times = []
    data = []
    for i, (label, path) in enumerate(RUNS):
        meta = json.loads((path / "run.json").read_text())
        folder = path / "quality"
        tasks = {
            k: bench.rows(folder / f"{k}.jsonl")
            for k in COUNTS
            if (folder / f"{k}.jsonl").exists()
        }
        rows = [r for group in tasks.values() for r in group]
        data.append(tasks)
        complete = meta["phases"]["quality"] == "complete"
        assert complete == (i < 4)
        for k, group in tasks.items():
            assert len({r["id"] for r in group}) == len(group)
            if complete:
                assert len(group) == COUNTS[k]
        if complete:
            assert tasks.keys() == COUNTS.keys()
        tier = "Capped" if i < 3 else "Full context"
        score = (
            f"{mean(stats(v)['accuracy'] for v in tasks.values()):.2%}"
            if complete
            else "Incomplete"
        )
        n = len(rows)
        report.append(
            f"| [{label}](../../{path.relative_to('results')}/run.json) | {tier} | {n:,} | {score} | {stats(rows)['truncated']} | {duration(meta['elapsed_seconds'])} |"
        )
        t = [r["ended"] - r["started"] for r in rows]
        output = [r["usage"]["completion_tokens"] for r in rows]
        times.append(
            f"| {label} | {tier} | {mean(t):.2f}s | {median(t):.2f}s | {mean(output):,.1f} | {median(output):,g} | {meta['elapsed_seconds'] / n:.2f}s |"
        )
    report.extend(
        [
            "",
            "## Accuracy by task",
            "",
            "| Test | Qwen4 capped | NemoChonk capped | Muse-Glimmer capped | Qwen4 full context | Qwen4 change |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for k, label in zip(COUNTS, TASKS, strict=True):
        groups = [d[k] for d in data[:4]]
        assert (
            len({frozenset((r["id"], r["prompt_sha256"]) for r in v) for v in groups})
            == 1
        )
        scores = [stats(v)["accuracy"] for v in groups]
        report.append(
            "| "
            + " | ".join(
                [
                    label,
                    *[f"{a:.2%}" for a in scores],
                    f"{100 * (scores[3] - scores[0]):+.2f} pp",
                ]
            )
            + " |"
        )
    partial = data[4]["ifeval"]
    assert {(r["id"], r["prompt_sha256"]) for r in partial} <= {
        (r["id"], r["prompt_sha256"]) for r in data[1]["ifeval"]
    }
    report.extend(
        [
            "",
            f"NemoChonk full context scored {stats(partial)['correct']}/{len(partial)} completed IFEval responses. The interrupted summary was last checkpointed at 50. The JSONL records contain the final count. No full-suite comparison is available for that configuration.",
            "",
            "## Time and generated tokens per answer",
            "",
            "| Configuration | Budget | Mean request | Median request | Mean tokens | Median tokens | Wall per scored answer |",
            "|---|---|---:|---:|---:|---:|---:|",
            *times,
            "",
            "Request times include prompt processing and generation. Generated tokens include reasoning and exclude prompt tokens. Per-request figures only cover finished answers. Wall time includes startup, grading, overlap and work on unfinished requests. The two outstanding NemoChonk requests account for most of its elapsed time.",
            "",
            "Qwen4 changed both reasoning and token limits. The low run averaged 3,010 reasoning tokens per answer. Twenty answers had reasoning closed by the engine to preserve space for a final answer. These returned without length cutoffs. Twenty-three answers exceeded 100,000 generated tokens.",
            "",
            "Each completed task used three solo prompts followed by two client slots. The batching JSON in each completed capture reports overlap and rate estimates. The solo and paired prompts differ, so the ratio is approximate. See the [answer index](answers-at-stop.jsonl) and [method](../../../scripts/quality/README.md). Local raw responses and logs are excluded.",
        ]
    )
    print("\n".join(report))


if __name__ == "__main__":
    main()
