"""Measure Flash Next using the shared Qwen4 wave fixtures and scoring."""

import argparse
import datetime
import fcntl
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import time

from profiles import FAMILY, PROFILES, ROOT

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alternatives"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alternatives.measure import CONFIGS, verify_build

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flash"))
from run import bench, memory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=[*PROFILES, "faf"])
    parser.add_argument("workload", choices=["control", "short", "32k", "chat"])
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    if any(os.getenv(k) for k in ("MUSE_ENGINE", "NEMO_PROFILE", "PLAN", "FULL_HEAD")):
        parser.error("Unset conflicting launch overrides")
    os.chdir(bench.ROOT)
    engine, workload = args.profile, args.workload
    adapter = "alternatives" if engine == "faf" else "flash-next"
    if engine == "faf":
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
        ALT_MODEL=FAMILY,
        ALT_PROFILE=engine,
        NEXT_ENGINE=engine,
        NEXT_DIGEST=meta.get("digest", ""),
        MODE=mode,
        WAVE_MAX=str(slots),
        NEXT_CTX=str(ctx),
    )
    options = bench.extra(engine, mode)
    if workload in ("control", "32k"):
        options["ignore_eos"] = True
    meta.update(
        model=FAMILY,
        engine=engine,
        mode=mode,
        workload=workload,
        slots=slots,
        context=ctx,
        options=options,
        phases={"waves": "running"},
    )
    if args.plan:
        bench.run(bench.launcher(adapter), "waves", env=dict(os.environ, PLAN="1"))
        return
    if not (ROOT / engine).is_dir():
        raise FileNotFoundError(ROOT / engine)
    with Path("results/.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        bench.unoccupied()
        if (
            sp.run(["fuser", "/dev/kfd", *Path("/dev/dri").glob("render*")]).returncode
            != 1
            or int(Path("/sys/class/drm/card0/device/gpu_busy_percent").read_text()) > 5
        ):
            raise RuntimeError("GPU busy")
        dest = (
            Path("results")
            / FAMILY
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
                    "raw",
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
                    json.dumps(options),
                )
                with (out / "scores.jsonl").open("w") as f:
                    bench.run(bench.PY, "scripts/common/scores.py", path, stdout=f)
            meta["phases"]["waves"] = "complete"
        except BaseException:
            meta["phases"]["waves"] = "failed"
            raise
        finally:
            meta["elapsed_seconds"] = time.monotonic() - start
            bench.write(dest / "run.json", meta)


if __name__ == "__main__":
    main()
