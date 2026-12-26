"""Validate complete cold speed runs against fixed prompt bodies and timing formulas."""

import hashlib
import math
from pathlib import Path
from statistics import median

import benchmark as bench


def summarize(path, meta, sizes, transform, allowed_overhead, details):
    key = meta["profile"]
    rows = bench.rows(path / "speed/speed.jsonl")
    if [(r["repeat"], r["case"]) for r in rows] != [
        (n, name) for n in range(1, 4) for name in sizes
    ]:
        raise ValueError(f"Missing repeats {path}")
    launches = meta["speed_protocol"].get("launches_per_repeat", 1)
    warm = bench.rows(path / "speed/warmup.jsonl")
    if [
        r["repeat"] for r in warm if r.get("case") == "warmup" and not r.get("error")
    ] != [n for n in (1, 2, 3) for _ in range(launches)]:
        raise ValueError("Missing warm-up")
    cases = []
    overhead = set()
    for i, (name, count) in enumerate(sizes.items()):
        text = transform(Path("data/speed", name + ".txt").read_text())
        digest = hashlib.sha256(text.encode()).hexdigest()
        samples = rows[i::6]
        for r in samples:
            if (
                r["prompt_sha256"] != digest
                or r["model"] != meta["model"]
                or r["output_tokens"] != 128
                or bench.cached_tokens(r) != 0
                or r["timing"] != "client"
                or not math.isclose(r["prefill_tps"], r["input_tokens"] / r["ttft"])
                or not math.isclose(r["decode_tps"], 127 / r["decode_wall"])
            ):
                raise ValueError(f"Invalid stream {name}")
            overhead.add(r["input_tokens"] - count)
        case = {"name": name, "input": samples[0]["input_tokens"]}
        for metric in ("decode_tps", "prefill_tps", "ttft"):
            values = [r[metric] for r in samples]
            case[metric] = median(values)
            case[metric + "_range"] = [min(values), max(values)]
        cases.append(case)
    if len(overhead) != 1 or next(iter(overhead)) not in allowed_overhead:
        raise ValueError(f"Check chat template overhead {overhead}")
    return {
        "profile": key,
        **details,
        "run": path.name,
        "version": meta["version"],
        "cases": cases,
        "decode": median(c["decode_tps"] for c in cases),
        "prefill": median(c["prefill_tps"] for c in cases),
        "ttft": median(c["ttft"] for c in cases),
    }
