"""Recompute complete, matched wave series from immutable client streams."""

import argparse
from oom import confirmed
import json
from pathlib import Path
from statistics import median
import sys
from profiles import (
    CHAT_FAMILIES,
    chat_settings,
    FAMILY,
    DEEPSEEK,
    DS_FAMILY,
    ds_settings,
    ds_tokenizer,
)
from series import REPEATS
from benchmark import rows, extra
from long_waves import hashes, SIZES
from scores import score_records, WAVES

BASE = Path("results") / FAMILY


def validate(folder, expected, workload, prompts):
    meta = json.loads((folder / "run.json").read_text())
    engine = expected["profile"]
    required = dict(engine=engine, workload=workload, phases={"waves": "complete"})
    if engine in CHAT_FAMILIES:
        if workload not in ("chat", "short"):
            raise ValueError(f"{folder}: unsupported workload")
        required.update(chat_settings(engine))
        mode = required["mode"]
    elif engine in DEEPSEEK:
        required.update(ds_settings(engine, workload))
        mode = required["mode"]
    else:
        mode = "mtp" if engine == "faf" else expected["mode"]
        options = extra(engine, mode)
        if engine == "crucible" and expected.get("version") == "0.63.0":
            options["cache_control"] = "bypass"
        if workload in SIZES and (
            engine != "crucible" or expected.get("version") == "0.63.0"
        ):
            options["ignore_eos"] = True
        required.update(
            model=FAMILY,
            mode=mode,
            slots=16 if workload == "short" else 8,
            options=options,
            context=36864 if workload in SIZES else 8192,
        )
        for key in [
            "quant",
            "sources",
            "version",
            "digest" if engine != "faf" else "build",
        ]:
            required[key] = expected[key]
    oom = confirmed(folder) if engine == "ds-loom" else None
    if oom:
        required["phases"] = {"waves": "failed"}
    if any(meta.get(k) != v for k, v in required.items()):
        raise ValueError(f"{folder}: profile mismatch")
    path = folder / "waves/waves.jsonl"
    waves = rows(path)
    if [r["wave"] for r in waves] != list(
        "ABCDEFGH" if workload == "short" and not oom else "ABCDEFG"
    ):
        raise ValueError(f"{path}: wrong waves")
    if oom:
        last = waves.pop()
        if last["concurrency"] != 8 or not any("error" in r for r in last["requests"]):
            raise ValueError(f"{path}: missing C8 failure")
    for w in waves:
        key = w["wave"]
        req = w["requests"]
        peak = max(sum(s["first"] <= r["first"] <= s["last"] for s in req) for r in req)
        if (
            w["engine"],
            w["mode"],
            w["api"],
            w["model"],
            w["concurrency"],
            w["peak_overlap"],
        ) != (
            engine,
            mode,
            required.get("api", "raw"),
            required["model"],
            len(WAVES[key]),
            peak,
        ):
            raise ValueError(f"{path}: wrong engine or overlap")
        if prompts:
            for r in req:
                if (
                    r["prompt_sha256"] != prompts[key + str(r["lane"])]
                    or (r["input"], r["output"]) != SIZES[workload]
                ):
                    raise ValueError(f"{path}: unmatched continuation")
    levels = list(score_records(waves, path))
    if levels != rows(folder / "waves/scores.jsonl") or any(
        s["cached_requests"] for s in levels
    ):
        raise ValueError(f"{path}: score or cache mismatch")
    return levels


def report(deepseek=False, family=None):
    base = Path("results") / DS_FAMILY if deepseek else BASE
    alt = "ds-loom" if deepseek else "faf"
    if family:
        base = Path("results") / family
        profiles = [
            {"profile": name}
            for name, group in CHAT_FAMILIES.items()
            if group == family
        ]
    else:
        profiles = json.loads((base / "speed.json").read_text()) + json.loads(
            (base / alt / "speed.json").read_text()
        )
    result = []
    for workload, n in REPEATS.items():
        for p in profiles:
            paths = []
            memory_stops = []
            for path in sorted((base / p["profile"]).glob("*/run.json")):
                meta = json.loads(path.read_text())
                if meta.get("workload") != workload:
                    continue
                if meta["phases"].get("waves") == "complete":
                    paths.append(path.parent)
                elif meta["engine"] == "ds-loom" and confirmed(path.parent):
                    memory_stops.append(path.parent)
            # A complete retry replaces an OOM capture, never a successful run.
            if len(paths) < n:
                paths = sorted(paths + memory_stops[-(n - len(paths)):])
            if len(paths) < n:
                continue
            if len(paths) > n:
                raise ValueError(f"Ambiguous series: {paths}")
            prompts = (
                hashes(
                    workload,
                    ds_tokenizer() if deepseek else "data/tokenizer.json",
                    added_tokens=int(p["profile"] == "htr-155"),
                )
                if workload in SIZES
                else None
            )
            captures = [validate(path, p, workload, prompts) for path in paths]
            failures = [
                dict(run=path.name, **info)
                for path in paths
                if (info := confirmed(path))
            ]
            if failures:
                captures = [
                    [s for s in run if s["concurrency"] < 8] for run in captures
                ]
            levels = []
            for group in zip(*captures, strict=True):
                metrics = {
                    k: median(r[k] for r in group)
                    for k in ("decode", "end_to_end", "median_ttft")
                }
                levels.append(
                    dict(
                        concurrency=group[0]["concurrency"],
                        **metrics,
                        overlap=[r["min_peak_overlap"] for r in group],
                        cache_unreported=sum(r["cache_unreported"] for r in group),
                    )
                )
            result.append(
                dict(
                    profile=p["profile"],
                    workload={"short": "independent", "32k": "long"}.get(
                        workload, workload
                    ),
                    runs=[path.name for path in paths],
                    levels=levels,
                    **({"failures": failures} if failures else {}),
                )
            )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--deepseek", action="store_true")
    group.add_argument("--family", choices=sorted(set(CHAT_FAMILIES.values())))
    args = parser.parse_args()
    table = report(args.deepseek, args.family)
    with args.output.open("x") as f:
        print(json.dumps(table, indent=2, allow_nan=False), file=f)
