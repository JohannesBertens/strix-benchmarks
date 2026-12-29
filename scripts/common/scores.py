"""Print pooled client throughput and KV occupancy bounds for complete runs."""

import json
import statistics
import sys
from pathlib import Path

from benchmark import cached_tokens
from run import WAVES


def score(path):
    records = [
        json.loads(line) for line in path.read_text().splitlines() if line.strip()
    ]
    yield from score_records(records, path)


def score_records(records, path):
    if len({r["wave"] for r in records}) != len(records) or not set(
        r["wave"] for r in records
    ) <= set(WAVES):
        raise ValueError(
            f"{path}: expected exactly one result per wave"
        )  # (any subset of WAVES: G = C8)
    long_run = "prompt_sha256" in records[0]["requests"][0] if records else False
    for concurrency in sorted({r["concurrency"] for r in records}):
        waves = [r for r in records if r["concurrency"] == concurrency]
        requests = [s for r in waves for s in r["requests"]]
        assert len(requests) == max(
            8, concurrency
        )  # 4 waves x 2, 2 x 4, 1 x 8, or 1 x 16
        assert {r["wave"] for r in waves} <= set(WAVES) and len(waves) >= 1
        for r in waves:
            assert [s["lane"] for s in r["requests"]] == WAVES[r["wave"]]
        for s in requests:
            assert (
                "error" not in s and s["start"] <= s["first"] <= s["last"] <= s["end"]
            )
            if long_run:
                from long_waves import SIZES

                assert s["input"] == s["expected"]
                assert (s["input"], s["output"]) in SIZES.values()
            else:
                assert (
                    0 < s["output"] <= 512
                    and (s["input"] or s["expected"]) + 512 <= 5000
                )
        total = sum(s["output"] for s in requests)
        cached = [cached_tokens(s) for s in requests]
        yield dict(
            engine=records[0]["engine"],
            mode=records[0]["mode"],
            concurrency=concurrency,
            output=total,
            cached_tokens=sum(cached) if None not in cached else None,
            cached_requests=sum(bool(n) for n in cached),
            cache_unreported=cached.count(None),
            decode=(total - len(requests)) / sum(r["decode_seconds"] for r in waves),
            end_to_end=total / sum(r["elapsed"] for r in waves),
            median_ttft=statistics.median(s["first"] - s["start"] for s in requests),
            min_peak_overlap=min(r["peak_overlap"] for r in waves),
            largest_wave_tokens=max(
                sum((s["input"] or s["expected"]) + s["output"] for s in r["requests"])
                for r in waves
            ),
        )


if __name__ == "__main__":
    for argument in sys.argv[1:]:
        for row in score(Path(argument)):
            print(json.dumps(row))
