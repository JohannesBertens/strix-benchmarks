"""Audit the two fresh rounds and report paired task accuracy changes."""

import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean

from batching import metrics
from compare import LABELS, TASKS, duration
from ledger import write_index
from run import CONTEXT, COUNTS, LIMITS, bench, summarize


def read(path, profile, low):
    meta = json.loads((path / "run.json").read_text())
    effort = "low" if low or profile != "qwen4" else "off"
    limits = {"context": CONTEXT[profile]} if low else LIMITS
    if (
        meta["phases"] != {"quality": "complete"}
        or meta["profile"] != profile
        or meta["counts"] != COUNTS
        or meta["temperature"] != 0
        or meta["limits"] != limits
        or meta["concurrency"] != 2
        or meta["options"].get("reasoning_effort", "off") != effort
        or (
            profile == "qwen4"
            and meta["options"]["chat_template_kwargs"]["enable_thinking"] != low
        )
    ):
        raise ValueError(f"Incorrect settings or incomplete capture: {path}")
    folder = path / "quality"
    summary = json.loads((folder / "summary.json").read_text())
    tasks = {}
    for task, count in COUNTS.items():
        rows = bench.rows(folder / f"{task}.jsonl")
        if (
            len(rows) != count
            or len({r["id"] for r in rows}) != count
            or summarize(rows) != summary[task]
        ):
            raise ValueError(f"Invalid summary {path} {task}")
        for row in rows:
            o = row["origin"]
            raw = Path(o["response"]).read_bytes()
            if (
                o["effort"] != effort
                or o["limits"] != limits
                or hashlib.sha256(raw).hexdigest() != o["response_sha256"]
            ):
                raise ValueError(f"Invalid source {path} {task} {row['id']}")
            response = json.loads(raw)
            if (
                response["usage"] != row["usage"]
                or response["choices"][0]["finish_reason"] != row["finish"]
            ):
                raise ValueError("Response metadata mismatch")
        tasks[task] = sorted(rows, key=lambda r: r["id"])
    return meta, tasks


def stats(rows):
    return {
        "correct": sum(r["correct"] for r in rows),
        "accuracy": mean(r["correct"] for r in rows),
        "truncated": sum(r["finish"] == "length" for r in rows),
        "answer_room": sum(
            (r["usage"].get("completion_tokens_details") or {}).get(
                "reasoning_closed_by"
            )
            == "answer_room"
            for r in rows
        ),
        "tokens": sum(r["usage"]["completion_tokens"] for r in rows),
    }


def compare(paths):
    reference = {}
    results = []
    for label, profile, path1, path2 in zip(
        LABELS, CONTEXT, paths[:3], paths[3:], strict=True
    ):
        first, base = read(path1, profile, False)
        second, low = read(path2, profile, True)
        if any(
            first[k] != second[k]
            for k in ("engine", "model", "version", "mode", "revision", "fixtures")
        ):
            raise ValueError("Different configurations")
        tasks = {}
        for task in COUNTS:
            for rows in [base[task], low[task]]:
                ids = [(r["id"], r["prompt_sha256"]) for r in rows]
                if reference.setdefault(task, ids) != ids:
                    raise ValueError(f"Different prompts for {label} {task}")
            pairs = list(zip(base[task], low[task], strict=True))
            tasks[task] = {
                "baseline": stats(base[task]),
                "low": stats(low[task]),
                "gained": sum(not a["correct"] and b["correct"] for a, b in pairs),
                "lost": sum(a["correct"] and not b["correct"] for a, b in pairs),
                "recovered_from_length": sum(
                    not a["correct"] and a["finish"] == "length" and b["correct"]
                    for a, b in pairs
                ),
            }
        result = {"model": label, "tasks": tasks}
        for name, meta, data, path in [
            ("baseline", first, base, path1),
            ("low", second, low, path2),
        ]:
            result[name] = {
                "mean": mean(t[name]["accuracy"] for t in tasks.values()),
                "elapsed": duration(
                    meta["elapsed_seconds"] + meta.get("previous_seconds", 0)
                ),
                "source": str(path),
                "batching": metrics(data),
                **{
                    k: sum(t[name][k] for t in tasks.values())
                    for k in ("correct", "truncated", "tokens", "answer_room")
                },
            }
        results.append(result)
    return results


def markdown(results):
    lines = [
        "# Fresh baseline and low reasoning with full context",
        "",
        "Each model answered the same 2,103 prompts in each round. Each cell shows baseline → low and the change in percentage points. The mean weights the five tests equally.",
        "",
        "| Test | Qwen4 | NemoChonk | Muse-Glimmer |",
        "|---|---:|---:|---:|",
    ]
    for task, title in [*zip(COUNTS, TASKS, strict=True), (None, "Mean")]:
        values = []
        for r in results:
            source, key = (r["tasks"][task], "accuracy") if task else (r, "mean")
            a, b = source["baseline"][key], source["low"][key]
            values.append(f"{a:.2%} → {b:.2%} ({100 * (b - a):+.2f})")
        lines.append("| " + " | ".join([title, *values]) + " |")
    lines.extend(
        [
            "",
            "| Model | Newly correct | Newly wrong | Correct | Length finishes | Output tokens | Wall time |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in results:
        changes = [
            str(sum(t[k] for t in r["tasks"].values())) for k in ["gained", "lost"]
        ]
        for k in ["correct", "truncated", "tokens", "elapsed"]:
            changes.append(" → ".join(str(r[s][k]) for s in ["baseline", "low"]))
        lines.append("| " + " | ".join([r["model"], *changes]) + " |")
    lines.extend(
        [
            "",
            "The baseline used the original 2,048 or 4,096 token budgets. Qwen4 went from thinking off to low. The others stayed on low. The second round used each server’s available context. Both rounds used the same deterministic prompts, temperature zero, graders and up to two concurrent clients. All length finishes remain in the score.",
            "",
            "## Batching",
            "",
            "The rate comparison uses different prompts. It is an estimate based on single-client calibration for each task. Overlap measures client requests, including prefill.",
        ]
    )
    for r in results:
        for s in ("baseline", "low"):
            m = r[s]["batching"]
            b = m["overall"]["batch"]
            lines.append(
                f"- {r['model']} {s} reached {b['peak']} clients with {b['paired_fraction']:.1%} overlap, {b['tokens_per_second']:.1f} output tokens/s and an estimated throughput ratio of {m['matched_task_ratio']:.2f}×. The server reserved answer space on {r[s]['answer_room']} reported traces."
            )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=6)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    results = compare(args.paths)
    report = markdown(results)
    args.destination.mkdir(parents=True, exist_ok=True)
    write_index(args.destination / "answers.jsonl", args.paths)
    for ext, text in [("md", report), ("json", json.dumps(results, indent=2) + "\n")]:
        with (args.destination / f"baseline-low.{ext}").open("x") as f:
            f.write(text)
    print(report)
