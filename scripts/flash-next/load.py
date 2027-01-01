"""Measure Flash Next or DeepSeek using the shared Qwen4 wave fixtures and scoring."""

import argparse
import datetime
import fcntl
import json
import os
import sys
import time
from pathlib import Path

from profiles import (
    CHAT_FAMILIES,
    DEEPSEEK,
    DS_FAMILY,
    FAMILY,
    PROFILES,
    ROOT,
    chat_settings,
    ds_settings,
    ds_tokenizer,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alternatives"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alternatives.measure import CONFIGS, verify_build

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flash"))
from run import bench, gpu_device, memory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "profile", choices=[*PROFILES, "faf", *DEEPSEEK, *CHAT_FAMILIES]
    )
    parser.add_argument("workload", choices=["control", "short", "32k", "chat"])
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    if any(os.getenv(k) for k in ("MUSE_ENGINE", "NEMO_PROFILE", "PLAN", "FULL_HEAD")):
        parser.error("Unset conflicting launch overrides")
    os.chdir(bench.ROOT)
    engine, workload = args.profile, args.workload
    adapter = "alternatives" if engine == "faf" else "flash-next"
    family = DS_FAMILY if engine in DEEPSEEK else FAMILY
    if engine in CHAT_FAMILIES:
        if workload not in ("short", "chat"):
            parser.error("Native chat profiles cannot run raw continuations")
        family = CHAT_FAMILIES[engine]
        adapter = {"fitq2": "hy41", "hy-osmos": "alternatives"}.get(engine, "flash")
        meta = chat_settings(engine)
        mode = meta["mode"]
        os.environ["FLASH_PROFILE"] = engine
        if not args.plan and engine == "fitq2":
            import hashlib

            if (
                hashlib.sha256(
                    Path(".cache/warpgrid/src/warpgrid").read_bytes()
                ).hexdigest()
                != meta["binary_sha256"]
            ):
                raise ValueError("WarpGrid binary mismatch")
        if not args.plan and engine == "hy-osmos":
            verify_build(engine, meta)
    elif engine in DEEPSEEK:
        adapter = "htr" if engine == "htr-155" else "alternatives"
        meta = ds_settings(engine, workload)
        mode = meta["mode"]
        if not args.plan:
            import hashlib

            source = json.loads(
                (
                    Path("results") / family / engine / meta["speed"] / "run.json"
                ).read_text()
            )
            if engine == "htr-155":
                from htr.measure import BINARY

                if (
                    hashlib.sha256(BINARY.read_bytes()).hexdigest()
                    != source["binary_sha256"]
                ):
                    raise ValueError("HTR binary mismatch")
            else:
                verify_build(engine, meta)
                pkg = Path(
                    ".cache/next3/DeepSeek-V4.1-Flash-1214-Strix-Halo-loom/build-target-waves/pkg/model.json"
                )
                meta["package_sha256"] = hashlib.sha256(pkg.read_bytes()).hexdigest()
    elif engine == "faf":
        meta = {
            k: v
            for k, v in CONFIGS["faf"].items()
            if k in ("engine", "version", "quant", "build", "sources")
        }
        if not args.plan:
            verify_build(engine, meta)
        mode = "mtp"
    else:
        meta = dict(PROFILES[engine])
        mode = meta["mode"]
    slots = 16 if workload == "short" else 8
    ctx = 36864 if workload in ("control", "32k") else 8192
    os.environ.update(
        ALT_MODEL=meta.get("model", FAMILY),
        ALT_PROFILE=engine,
        NEXT_ENGINE=engine,
        NEXT_DIGEST=meta.get("digest", ""),
        MODE="ar" if engine in DEEPSEEK or family == "hy41" else mode,
        WAVE_MAX=str(slots),
        NEXT_CTX=str(ctx),
    )
    options = bench.extra(engine, mode)
    if workload in ("control", "32k") and (
        engine != "crucible" or meta.get("version") == "0.63.0"
    ):
        options["ignore_eos"] = True
    meta.update(
        model=meta.get("model", FAMILY),
        engine=engine,
        mode=mode,
        workload=workload,
        slots=meta.get("slots", slots),
        context=meta.get("context", ctx),
        options=meta.get("options", options),
        phases={"waves": "running"},
    )
    if args.plan:
        bench.run(bench.launcher(adapter), "waves", env=dict(os.environ, PLAN="1"))
        return
    if family == FAMILY and not (ROOT / engine).is_dir():
        raise FileNotFoundError(ROOT / engine)
    with Path("results/.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # GPU teardown may outlive the listening socket. Never evict another user.
        deadline = time.monotonic() + 900
        while True:
            bench.unoccupied()
            idle = bench.gpu_clients_idle()
            busy = int((gpu_device() / "gpu_busy_percent").read_text())
            if idle and busy <= 5:
                break
            if time.monotonic() >= deadline:
                raise RuntimeError(
                    f"GPU still busy after 15 min (utilization {busy}%, clients idle {idle})"
                )
            print(
                f"Waiting for GPU release ({busy}%, clients idle {idle})",
                flush=True,
            )
            time.sleep(5)
        dest = (
            Path("results")
            / family
            / engine
            / datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S.%fZ")
        )
        out = dest / "waves"
        out.mkdir(parents=True)
        print(dest, workload, flush=True)
        bench.write(dest / "run.json", meta)
        start = time.monotonic()
        try:
            with (
                bench.telemetry(dest, meta),
                memory(meta),
                bench.endpoint(adapter, "waves", out, False) as model,
            ):
                path = out / "waves.jsonl"
                bench.run(
                    bench.PY,
                    "scripts/common/run.py",
                    "--base",
                    bench.BASE,
                    "--model",
                    model,
                    "--engine",
                    engine,
                    "--mode",
                    mode,
                    "--api",
                    meta.get("api", "raw"),
                    *(
                        ["--wave-tokenizer", ds_tokenizer()]
                        if engine in DEEPSEEK
                        else []
                    ),
                    "--waves",
                    "ABCDEFGH"[: 8 if slots == 16 else 7],
                    *(
                        ["--continuation", workload]
                        if workload in ("control", "32k")
                        else []
                    ),
                    "--out",
                    path,
                    "--extra-json",
                    json.dumps(meta["options"]),
                )
                if engine == "htr-155":
                    for line in path.read_text().splitlines():
                        for request in json.loads(line)["requests"]:
                            if bench.cached_tokens(request) != 0:
                                raise RuntimeError("Expected explicit zero prefix reuse on HTR waves")
                with (out / "scores.jsonl").open("w") as f:
                    bench.run(bench.PY, "scripts/common/scores.py", path, stdout=f)
            meta["phases"]["waves"] = "complete"
        except BaseException:
            meta["phases"]["waves"] = "failed"
            raise
        finally:
            meta["elapsed_seconds"] = time.monotonic() - start
            bench.write(dest / "run.json", meta)
            if engine == "ds-loom" and meta["phases"]["waves"] == "failed":
                bench.run(bench.PY, "scripts/flash-next/oom.py", dest)


if __name__ == "__main__":
    main()
