"""Run the pinned Tool Eval Bench suite with local mock tools and bounded or legacy settings."""

import argparse
import asyncio
import datetime
import fcntl
import json
import os
import subprocess as sp
import time
from contextvars import ContextVar
from pathlib import Path
from unittest.mock import patch

import tool_eval_bench
from run import (
    BOUNDED,
    CONTEXT,
    COUNTS,
    LIMITS,
    ROOT,
    TOOL_LIMITS,
    bench,
    post,
    tool_cap,
)
from tool_eval_bench.adapters import factory
from tool_eval_bench.api import run_benchmark
from tool_eval_bench.evals.scenarios import ALL_SCENARIOS_WITH_HARDMODE

VERSION = "3.3.0"
SCENARIOS = list(ALL_SCENARIOS_WITH_HARDMODE)


def configure(source, group, profile):
    meta = json.loads((source / "run.json").read_text())
    low = group == "low"
    expected_limits = (
        BOUNDED
        if group == "bounded"
        else ({"context": CONTEXT[profile]} if low else LIMITS)
    )
    if (
        meta["phases"] != {"quality": "complete"}
        or meta["profile"] != profile
        or meta["counts"] != COUNTS
        or meta["limits"] != expected_limits
        or meta["options"].get("reasoning_effort", "off")
        != ("off" if profile == "qwen4" and group == "baseline" else "low")
        or meta["temperature"] != 0
        or meta["concurrency"] != 2
    ):
        raise ValueError(f"Incompatible source {source}")
    if any(
        os.getenv(v) for v in ("MUSE_ENGINE", "NEMO_PROFILE", "PLAN", "CRUCIBLE_MODEL")
    ):
        raise ValueError("unset conflicting launcher overrides")
    os.environ.update(MODE=meta["mode"], QUALITY_SLOTS="2")
    if profile == "qwen4":
        os.environ["CRUCIBLE_BIN"] = str(ROOT / ".cache/crucible-v0.45.1")
        expected = "bench"
    elif profile == "nemochonk":
        engine, quant, revision = bench.NEMO_PROFILES["loom-q4"]
        if (engine, revision) != (meta["engine"], meta["revision"]):
            raise ValueError("NemoChonk profile mismatch")
        os.environ.update(NEMO_PROFILE="loom-q4", QUANT=quant, PRESET="chat-1m")
        expected = bench.NEMO
    else:
        from muse import MODEL

        os.environ["MUSE_ENGINE"] = "libosmos"
        expected = MODEL
    return expected, {
        k: meta[k]
        for k in (
            "engine",
            "version",
            "mode",
            "model",
            "profile",
            "revision",
            "options",
            "concurrency",
            "temperature",
        )
    }


async def evaluate(folder, model, meta):
    if tool_eval_bench.__version__ != VERSION or {s.id for s in SCENARIOS} != {
        f"TC-{i:02}" for i in range(1, 110)
    }:
        raise ValueError("Tool Eval Bench suite differs from the pinned release")
    profile = meta["profile"]
    low = meta["round"] == "low"
    prepared = 0
    bounded = meta["round"] == "bounded"
    current = ContextVar("current_scenario")

    async def start(scenario, index, total):
        current.set(scenario.id)

    class LocalAdapter(factory.OpenAICompatibleAdapter):
        async def _execute_chat(self, **kw):
            nonlocal prepared
            if kw["url"] != bench.BASE + "/v1/chat/completions":
                raise ValueError("Expected the managed local endpoint")
            body = kw["payload"]
            # Keep the unscored single-token warmup intact.
            if body.get("max_tokens") != 1:
                if bounded:
                    body.pop("max_completion_tokens", None)
                    body["max_tokens"] = tool_cap(current.get())
                elif low:
                    kw["timeout_seconds"] = None
                    body.pop("max_tokens", None)
                    body.pop("max_completion_tokens", None)
                    if profile != "muse":
                        prompt = {
                            k: v
                            for k, v in body.items()
                            if k not in ("stream", "stream_options")
                        }
                        if profile == "qwen4":
                            ids = await asyncio.to_thread(
                                post, "/v1/tokenize", prompt, None
                            )
                            body["max_tokens"] = (
                                CONTEXT[profile] - len(ids["tokens"]) + 1
                            )
                        else:
                            info = await asyncio.to_thread(
                                post, "/v1/chat/completions/input_tokens", prompt, None
                            )
                            body["max_tokens"] = CONTEXT[profile] - info["input_tokens"]
                prepared += 1
            return await super()._execute_chat(**kw)

    results = []

    async def record(scenario, result, index, total):
        row = {
            "id": scenario.id,
            "status": result.status.value,
            "points": result.points,
            "excluded": result.is_infrastructure_failure,
            "failure_kind": result.failure_kind,
            "safety": bool(result.safety_violation),
            "turns": result.turn_count,
            "turn_budget_exceeded": result.turn_budget_exceeded,
            "seconds": result.duration_seconds,
            "completion_tokens": result.completion_tokens,
        }
        if bounded:
            row["max_tokens_per_turn"] = tool_cap(scenario.id)
        results.append(row)
        with (folder / "scenarios.jsonl").open("a") as f:
            f.write(json.dumps(row) + "\n")
        bench.write(
            folder / "work" / f"{scenario.id}.json",
            {"trace": result.raw_log, "note": result.note},
        )
        print(
            len(results),
            total,
            scenario.id,
            result.status.value,
            result.failure_kind,
            flush=True,
        )

    with patch.object(factory, "OpenAICompatibleAdapter", LocalAdapter):
        report = await run_benchmark(
            model=model,
            base_url=bench.BASE,
            backend="unknown",
            wire_format="openai",
            scenarios=SCENARIOS,
            seed=42,
            temperature=0,
            timeout_seconds=TOOL_LIMITS["timeout"] if bounded else 600,
            concurrency=meta["concurrency"],
            max_turns=TOOL_LIMITS["default_turns"],
            reference_date="2026-03-20",
            extra_params=meta["options"],
            persist=False,
            probe_engine=False,
            on_scenario_start=start,
            on_scenario_result=record,
        )
    bench.write(folder / "work" / "report.json", report)
    if not prepared or len(results) != 109 or report["total_scenarios"] != 109:
        raise ValueError("Missing scored requests")
    return {
        "official_score": report["final_score"],
        "rating": report["rating"],
        "safety_warnings": len(report["safety_warnings"] or []),
        "requests": prepared,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("group", choices=["baseline", "low", "bounded"])
    parser.add_argument("profile", choices=list(CONTEXT))
    args = parser.parse_args()
    expected, meta = configure(args.source, args.group, args.profile)
    if args.profile == "muse" and os.environ.get("MUSE_OSMOS_VERSION"):
        from muse import osmos_build

        meta.update(osmos_build())
    run_suite(args.source, args.group, expected, meta, meta["engine"])


def run_suite(source, group, expected, meta, launcher):
    with (ROOT / "results/.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        bench.unoccupied()
        if (
            any(int(p.read_text()) for p in Path("/sys/class/drm").glob("card*/device/gpu_busy_percent"))
            or sp.run(["fuser", "/dev/kfd"], check=False).returncode != 1
        ):
            raise RuntimeError("GPU busy or availability unknown")
        root = source.parent / datetime.datetime.now(datetime.UTC).strftime(
            "%Y%m%dT%H%M%S.%fZ"
        )
        out = root / "tools"
        (out / "work").mkdir(parents=True)
        print(root, flush=True)
        meta.update(
            source=str(source),
            round=group,
            tool_eval_bench=VERSION,
            seed=42,
            reference_date="2026-03-20",
            max_turns=TOOL_LIMITS["default_turns"],
            hardmode=True,
            limits=TOOL_LIMITS
            if group == "bounded"
            else {"context": CONTEXT[meta["profile"]]}
            if group == "low"
            else {"per_turn": "TEB defaults", "timeout": 600},
            phases={"tools": "running"},
        )
        bench.write(root / "run.json", meta)
        start = time.monotonic()
        try:
            with bench.endpoint(launcher, "speed", out, False) as model:
                if model != expected:
                    raise ValueError(model)
                if launcher in ("flash", "htr"):
                    # Loom advertises health before lazy loading its 100+ GiB pack.
                    ready = time.monotonic()
                    reply = post(
                        "/v1/chat/completions",
                        {
                            "model": model,
                            "messages": [{"role": "user", "content": "Hello"}],
                            "max_tokens": 16,
                            "temperature": 0,
                            "stream": False,
                            **meta["options"],
                        },
                        1800,
                    )
                    if not reply.get("choices"):
                        raise RuntimeError("Server failed the unscored readiness request")
                    meta["readiness_seconds"] = time.monotonic() - ready
                    print("Server readiness complete", flush=True)
                summary = asyncio.run(evaluate(out, model, meta))
            bench.write(out / "summary.json", summary)
            meta["phases"]["tools"] = "complete"
        except BaseException as e:
            meta["phases"]["tools"] = "failed"
            meta["error"] = type(e).__name__
            raise
        finally:
            meta["elapsed_seconds"] = time.monotonic() - start
            bench.write(root / "run.json", meta)


if __name__ == "__main__":
    main()
