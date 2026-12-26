"""Model bounded runtimes from the local two-client December captures."""

from compare import LABELS, TASKS
from run import BOUNDED, TOOL_LIMITS, bench
from stopped import RUNS

# Fraction of the additional allowance consumed by previously capped responses,
# tool turns per scenario, mean generated tokens per tool turn.
CASES = {"short": (0, 2, 200), "planning": (0.5, 3, 400), "long": (1, 5, 800)}


def estimate(fraction, turns, per_turn):
    table = []
    for _, folder in (RUNS[3], RUNS[1], RUNS[2]):
        times = []
        total_seconds = total_tokens = 0
        for task, limit in BOUNDED.items():
            rows = bench.rows(folder / "quality" / f"{task}.jsonl")
            seconds = max(r["ended"] for r in rows) - min(r["started"] for r in rows)
            original = sum(r["usage"]["completion_tokens"] for r in rows)
            predicted = 0
            for row in rows:
                tokens = min(limit, row["usage"]["completion_tokens"])
                if row["finish"] == "length":
                    tokens += fraction * (limit - tokens)
                predicted += tokens
            times.append(seconds * predicted / original)
            total_seconds += seconds
            total_tokens += original
        # The multi-turn harness processes tool schemas and growing histories.
        # Allow 25% slower effective throughput than the observed task suite.
        times.append(109 * turns * per_turn / (0.75 * total_tokens / total_seconds))
        times.append(120)  # two server launches and transitions
        table.append(times)
    return table


def main():
    print("Low reasoning, two clients, three sequential models. No inference.")
    print("Task (tokens)".ljust(25), *(f"{label:>14}" for label in [*LABELS, "Total"]))
    for case, params in CASES.items():
        table = estimate(*params)
        if case == "planning":
            labels = [
                f"{label} ({limit})"
                for label, limit in zip(TASKS, BOUNDED.values(), strict=True)
            ]
            for label, row in zip(
                [*labels, "Tool Eval (109)", "Launch overhead"],
                zip(*table, strict=True),
                strict=True,
            ):
                print(
                    label.ljust(25), *(f"{s / 60:10.1f} min" for s in (*row, sum(row)))
                )
        totals = list(map(sum, table))
        print(case.ljust(25), *(f"{s / 3600:12.2f} h" for s in [*totals, sum(totals)]))
    print("Tool limits:", TOOL_LIMITS)
    print("Scenarios, not confidence bounds. Optional length retries excluded.")


if __name__ == "__main__":
    main()
