"""Single-client Mistral 5 Flash speed with the common streaming harness."""

import argparse
import contextlib
import datetime
import fcntl
import os
import signal
import subprocess as sp
import sys
import threading
import time
from pathlib import Path

from download import REVISIONS, WHEEL

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import benchmark as bench


def gpu_device():
    """Find the Strix Halo GPU regardless of DRM card numbering."""
    devices = [
        path.parent
        for path in Path("/sys/class/drm").glob("card[0-9]*/device/gpu_busy_percent")
        if path.parent.parent.name[4:].isdigit()
        and (path.parent / "vendor").read_text().strip() == "0x1002"
        and (path.parent / "mem_info_gtt_used").exists()
    ]
    if len(devices) != 1:
        raise RuntimeError(f"Expected one AMD GPU, found {devices}")
    return devices[0]


@contextlib.contextmanager
def memory(meta):
    """Track unified memory and unwind the managed endpoint on severe pressure."""
    stop = threading.Event()
    stats = meta["memory"] = {}
    gpu = gpu_device()

    def sample():
        info = {
            key: int(value.split()[0])
            for key, value in (
                line.split(":", 1)
                for line in Path("/proc/meminfo").read_text().splitlines()
            )
        }
        available = info["MemAvailable"] * 1024
        used = (info["SwapTotal"] - info["SwapFree"]) * 1024
        stats.setdefault("swap_start_bytes", used)
        stats["swap_peak_bytes"] = max(used, stats.get("swap_peak_bytes", 0))
        stats["available_min_bytes"] = min(
            available, stats.get("available_min_bytes", available)
        )
        for pool in ["gtt", "vram"]:
            key = pool + "_peak_bytes"
            stats[key] = max(
                stats.get(key, 0), int((gpu / f"mem_info_{pool}_used").read_text())
            )
        return available

    def watch():
        low = 0
        while not stop.wait(1):
            low = low + 1 if sample() < 512 * 1024**2 else 0
            if low >= 3:
                stats["pressure_abort"] = True
                os.kill(os.getpid(), signal.SIGINT)
                return

    sample()
    worker = threading.Thread(target=watch)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join()
        sample()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=REVISIONS)
    parser.add_argument("--short", action="store_true")
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    if any(os.getenv(k) for k in ("MUSE_ENGINE", "NEMO_PROFILE", "PLAN")):
        parser.error("Unset conflicting engine overrides")
    profile = args.profile
    os.chdir(bench.ROOT)
    os.environ.update(FLASH_PROFILE=profile, MODE="mtp")
    repeats = 1 if args.short else bench.SPEED_REPEATS
    meta = {
        "model": "mistral-5-flash-422b-" + profile,
        "engine": "loom",
        "mode": "mtp",
        "version": "0.3.0+ciru.6",
        "wheel_sha256": WHEEL,
        "text_only": True,
        "rows": 1,
        "context": 196608,
        "prefill_capacity": 1024,
        "draft_depth": 3,
        "weight_slab_mib": 64 if profile == "crown" else 1024,
        "state_slab_mib": 8 if profile == "crown" else 64,
        "profile": profile,
        "revision": REVISIONS[profile],
        "reasoning_effort": "low",
        "phases": {"speed": "running"},
        "speed_protocol": {
            "timing": "client",
            "repeats": repeats,
            "short": args.short,
            "warmup_requests_per_suite": 1,
            "prefix_cache_capacity": 0,
            "session_cache_capacity": 0,
        },
    }
    execute(args, meta, "flash", "mistral-5-flash")


def execute(args, meta, adapter, family):
    profile = args.profile
    repeats = meta["speed_protocol"]["repeats"]
    if args.plan:
        print(meta, flush=True)
        bench.run(bench.launcher(adapter), "speed", env=dict(os.environ, PLAN="1"))
        return
    with Path("results/.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        bench.unoccupied()
        if (
            sp.run(
                ["fuser", "/dev/kfd", *Path("/dev/dri").glob("render*")], check=False
            ).returncode
            != 1
            or int((gpu_device() / "gpu_busy_percent").read_text()) > 5
        ):
            raise RuntimeError("GPU busy")
        dest = (
            Path("results")
            / family
            / profile
            / datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S.%fZ")
        )
        out = dest / "speed"
        out.mkdir(parents=True)
        print(dest, flush=True)
        bench.write(dest / "run.json", meta)
        start = time.monotonic()
        try:
            with bench.telemetry(dest, meta), memory(meta):
                bench.speed(adapter, meta["mode"], out, False, repeats, args.short)
            meta["phases"]["speed"] = "complete"
        except BaseException:
            meta["phases"]["speed"] = "failed"
            raise
        finally:
            meta["elapsed_seconds"] = time.monotonic() - start
            bench.write(dest / "run.json", meta)


if __name__ == "__main__":
    main()
