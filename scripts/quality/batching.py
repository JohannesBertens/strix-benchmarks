"""Client concurrency and observed output rates, including uneven batch tails."""

import argparse
import json
from pathlib import Path

from run import COUNTS, bench


def measure(rows):
    events = {}
    tokens = 0
    for row in rows:
        stream = events.setdefault(row["capture"], [])
        stream.extend(((row["started"], 1), (row["ended"], -1)))
        tokens += row["usage"]["completion_tokens"]
    peak = 0
    active = paired = 0.0
    for stream in events.values():
        prev = running = 0
        for t, delta in sorted(stream):
            if running:
                active += t - prev
            if running == 2:
                paired += t - prev
            running += delta
            peak = max(peak, running)
            prev = t
    return {
        "count": len(rows),
        "tokens": tokens,
        "peak": peak,
        "active_seconds": active,
        "paired_fraction": paired / active if active else 0,
        "tokens_per_second": tokens / active if active else None,
    }


def batching(rows):
    solo, batch = [
        measure(
            [
                r
                for r in rows
                if r.get("clients") == n and not r.get("timing_unavailable")
            ]
        )
        for n in (1, 2)
    ]
    a, b = solo["tokens_per_second"], batch["tokens_per_second"]
    return {"solo": solo, "batch": batch, "observed_ratio": b / a if a and b else None}


def metrics(data):
    out = {k: batching(rows) for k, rows in data.items() if rows}
    # Estimate serial time for the batched tokens using the same task's
    # calibration rate. Exclude tasks that have no single-client sample.
    comparable = [v for v in out.values() if v["observed_ratio"]]
    seconds = sum(v["batch"]["active_seconds"] for v in comparable)
    out["matched_task_ratio"] = (
        sum(v["batch"]["tokens"] / v["solo"]["tokens_per_second"] for v in comparable)
        / seconds
        if seconds
        else None
    )
    out["overall"] = batching([r for rows in data.values() for r in rows])
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    folder = args.capture / "quality"
    data = {
        k: bench.rows(folder / f"{k}.jsonl")
        for k in COUNTS
        if (folder / f"{k}.jsonl").exists()
    }
    print(json.dumps(metrics(data), indent=2))
