"""Plan a stratified screen with archived responses. No inference or score changes."""

import argparse
import collections
import csv
import io
import json
import random
import statistics
import zipfile
from pathlib import Path

SIZES = {
    "quick": (20, 16, 12, 24, 28),
    "light": (50, 40, 30, 60, 70),
    "extended": (100, 80, 60, 120, 140),
}
REFERENCE = Path("results/reference/20261225T215937Z/quality.json")


def strata(tasks, cache):
    with zipfile.ZipFile(cache / "gpqa.zip") as z:
        data = z.read("dataset/gpqa_diamond.csv", pwd=b"deserted-untie-orchid")
    gpqa = list(csv.DictReader(io.StringIO(data.decode())))
    with (cache / "math.jsonl").open() as f:
        levels = {x["unique_id"]: x["level"] for x in map(json.loads, f)}
    groups = {}
    for task, items in tasks.items():
        pools = collections.defaultdict(list)
        for uid, _, record in items:
            if task == "ifeval":
                key = len(record.instruction_id_list)
            elif task == "gpqa_diamond":
                key = gpqa[uid]["High-level domain"]
            elif task == "math500":
                key = levels[uid]
            elif task == "mmlu_pro":
                key = uid.split("/")[0]
            else:
                key = "all"
            pools[key].append(uid)
        groups[task] = pools
    return groups


def allocate(pools, n):
    total = sum(map(len, pools.values()))
    quotas = {k: len(v) * n // total for k, v in pools.items()}
    for k in sorted(pools, key=lambda k: (-(len(pools[k]) * n % total), k))[
        : n - sum(quotas.values())
    ]:
        quotas[k] += 1
    return quotas


def select(groups, size="light", seed=0):
    selected = {}
    for task, n in zip(groups, SIZES[size], strict=True):
        pools = groups[task]
        quota = allocate(pools, n)
        ids = []
        for key in sorted(pools):
            pool = pools[key].copy()
            random.Random(f"strix-light-v1/{seed}/{task}/{key}").shuffle(pool)
            ids.extend(pool[: quota[key]])
        selected[task] = ids
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ids", choices=SIZES)
    args = parser.parse_args()
    import run

    groups = strata(run.load(), run.CACHE)
    if args.ids:
        print(json.dumps(select(groups, args.ids), indent=2))
        return
    profiles = {}
    for model in json.loads(REFERENCE.read_text())["runs"]:
        path = Path(model["source"]).parent
        scores = {}
        for task in run.COUNTS:
            rows = run.bench.rows(path / f"{task}.jsonl")
            assert len(rows) == run.COUNTS[task]
            scores[task] = {r["id"]: r["correct"] for r in rows}
        profiles[model["label"]] = scores
    means = [
        statistics.mean(statistics.mean(v.values()) for v in m.values())
        for m in profiles.values()
    ]
    print("Full means", dict(zip(profiles, means)))
    for size, limits in SIZES.items():
        errors = []
        task_errors = collections.defaultdict(list)
        ranks = 0
        for seed in range(1000):
            ids = select(groups, size, seed)
            results = []
            for m, baseline in zip(profiles.values(), means, strict=True):
                task_scores = []
                for task, values in m.items():
                    sample = sum(values[i] for i in ids[task]) / len(ids[task])
                    task_errors[task].append(
                        100 * abs(sample - statistics.mean(values.values()))
                    )
                    task_scores.append(sample)
                results.append(statistics.mean(task_scores))
                errors.append(100 * abs(results[-1] - baseline))
            ranks += all(
                (means[i] - means[j]) * (results[i] - results[j]) > 0
                for i in range(len(means))
                for j in range(i)
            )
            if seed == 0:
                print(size, "seed 0", results)
        print(
            sum(limits),
            "mean absolute error",
            round(statistics.mean(errors), 2),
            "95th percentile",
            round(sorted(errors)[2849], 2),
            "rank matches",
            ranks,
        )
        print(
            "Task mean absolute errors",
            {k: round(statistics.mean(v), 2) for k, v in task_errors.items()},
        )


if __name__ == "__main__":
    main()
