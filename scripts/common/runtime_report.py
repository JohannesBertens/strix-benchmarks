"""Reconcile UTC launcher intervals against saved client timings."""

import argparse
from collections import Counter
from datetime import datetime
from pathlib import Path

from benchmark import rows
from matrix import load, require


def seconds(a, b):
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds()


def clock(value):
    h, rem = divmod(round(value), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02}:{s:02}"


def account(events):
    phases, parts, engine, cases, workloads = (Counter() for _ in range(5))
    span = seconds(events[0]["start"], events[-1]["end"])
    gap = span
    for i, e in enumerate(events):
        path = Path(e["run"])
        name, phase = e["category"], e["phase"]
        meta = load(path / "run.json")
        require(not i or seconds(events[i - 1]["end"], e["start"]) >= 0, path)
        require(phase in meta["phases"], path)
        elapsed = seconds(e["start"], e["end"])
        phases[name] += elapsed
        gap -= elapsed
        if name == "discarded":
            parts["Excluded attempts"] += elapsed
            continue
        require(meta["phases"][phase] == "complete", path)
        folder = path / phase
        if phase == "kld":
            post = seconds(e["raw_finished"], e["scores_finished"])
            require(0 <= post <= elapsed, path)
            parts["KL verification and scoring after raw output"] += post
            parts["KL setup, capture, export and teardown"] += elapsed - post
            continue
        other = elapsed
        if phase == "speed":
            engine[meta["engine"]] += elapsed
            for r in rows(folder / "warmup.jsonl"):
                parts["Warm-up"] += r["wall_s"]
                other -= r["wall_s"]
            for r in rows(folder / "speed.jsonl"):
                cases[r["case"]] += r["wall_s"]
                parts["Single-request time to first text"] += r["ttft"]
                parts["Single-request generation after first text"] += r["decode_wall"]
                other -= r["ttft"] + r["decode_wall"]
        else:
            waves = phase == "waves"
            if waves:
                workloads[meta["options"].get("WAVE_PROFILE", "chat")] += elapsed
            for batch in rows(folder / ("waves.jsonl" if waves else "batches.jsonl")):
                req = batch["requests"]
                if batch.get("batch") == "warmup":
                    parts["Warm-up"] += batch["elapsed"]
                    other -= batch["elapsed"]
                    continue
                first = min(x["first"] for x in req)
                start = min(x["start"] for x in req)
                last = max(x["last"] for x in req)
                parts["Wave and trial time to earliest text"] += first - start
                parts["Wave and trial first-to-last text span"] += last - first
                other -= last - start
        require(other >= -0.1, path)
        parts["Startup, shutdown and other client overhead"] += other
    phases["Between launches"] = parts["Between launches"] = gap
    require(abs(sum(parts.values()) - span) < 0.1, events[-1])
    return span, phases, parts, engine, cases, workloads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    events = load(folder / "schedule.json")
    total, phases, parts, engine, cases, workloads = account(events)
    lines = [
        "# Time spent on the extended run",
        "",
        f"From {events[0]['start'][:19]} to {events[-1]['end'][:19]} UTC, the queue covered {len(events)} phase attempts in **{clock(total)}**. The [launch ledger](schedule.json) records start and finish times, run directories and the local raw and scored artifact completion times. This starts with the first additional concurrency launch. Earlier evidence reused by the reports and work after the final benchmark are outside the interval.",
        "",
        "Read the first two tables as separate views of the same wall time. The remaining tables break down specific subsets. Shares use the subtotal of each table. Excluded attempts include failed runs and the short Brane capture. Successful retries count under their final phase.",
        "",
        "Time to first text includes queuing, prefill and initial generation. During concurrent generation, some requests may still be processing prompts. Each batch counts once from the earliest request through the latest text. Residual time includes model load, readiness checks, teardown, input preparation and client bookkeeping. The KL timing split uses raw and score file completion times. These estimates cannot separate GPU kernels from host work.",
    ]
    for title, values in [
        ("By phase", phases),
        ("By activity", parts),
        ("Single-request speed by engine including setup", engine),
        ("Timed single-request prompts without setup", cases),
        ("Concurrency launches by workload", workloads),
    ]:
        lines.extend(
            ["", "## " + title, "", "| Item | h:mm:ss | Share |", "|---|---:|---:|"]
        )
        for name, value in values.most_common():
            lines.append(
                f"| {name} | {clock(value)} | {value / sum(values.values()):.1%} |"
            )
    (folder / "runtime.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
