"""Manage one engine at a time, retaining independent artifacts for each phase."""

import argparse
import contextlib
import datetime
import fcntl
import json
import math
import os
import signal
import socket
import statistics
import struct
import subprocess as sp
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "http://127.0.0.1:18088"
PY = sys.executable
VERSIONS = {
    "strix-lab": "9aab39ac",
    "snailgufo": "c4724bfc+379edb60",
    "ugollm": "9d1ca383",
    "abyss": "d573be60",
    "strix-qwen4": "96959d64",
    "brane": "e0174b09",
    "superroc": "0.26.2",
    "hon6": "7c144af9",
    "gfx1151": "59b7165+4bf73a8a",
    "strix-llama": "b13753",
    "crucible": "0.51.2",
    "gufo": "0.43.0",
    "halogen": "0.23.11",
    "loom": "0.3.0",
    "libstrix": "0.3.4",
    "libosmos": "0.34.3",
    "llama.cpp": "1.2.0",
    "paoai": "2.3.0",
    "fastasfuck": "1.8.0",
}
V2_ENGINES = {
    "strix-lab",
    "snailgufo",
    "ugollm",
    "abyss",
    "strix-qwen4",
    "brane",
    "hon6",
    "gfx1151",
    "strix-llama",
    "paoai",
    "crucible",
    "gufo",
    "halogen",
    "libosmos",
    "libstrix",
    "llama.cpp",
    "loom",
}
ARCHIVED = {"mbufo": "0.48.0"}
OFFLINE = {"libosmos", "mbufo", "loom", "halogen"}


NEMO = "mistralai/NemoChonk-Nano-95B-A7B-Preview"
QWEN = "Qwen4-35B-A3B"
NEMO_VERSIONS = {
    "loom": "0.3.0",
    "fastasfuck": "2.1.1",
    "gufo": "0.44.0",
    "libosmos": "0.35.5",
    "crucible": "0.51.2",
}
NEMO_PROFILES = {
    "ciru-masterclass": (
        "loom",
        "Ciru MASTERCLASS G4/G6U + MXFP4",
        "0183f980622f8db3940572bc015f226555812320",
    ),
    "ciru-crown": (
        "loom",
        "Ciru CROWN G7U + MXFP4",
        "ab41654ce6319ac88e3bea49949cfce7f084a76a",
    ),
    "gufo": ("gufo", "UD-Q4_K_XL", "10f5c6f8388c971c16585e8dea07d9e18f30bb04"),
    "libosmos": (
        "libosmos",
        "Q8 dense + MXFP4",
        "6871c8b93e49c12b3d68784932810b76f7abe18a",
    ),
    "crucible": ("crucible", "4.41 bpw", "9cd610c3f4de49ebdaed5ca745acee74757713d6"),
    "loom-q8": (
        "loom",
        "Safetensors Q8_0 + MXFP4",
        "da6e279a82c9b6f36ae87474efaf67431e34408b",
    ),
    "faf": (
        "fastasfuck",
        "near-native Q8_G64 + MXFP4",
        "8e3d5511c14459b3220b456970f7813567ef5123",
    ),
    "loom-q4": ("loom", "UD-Q4_K_XL", "10f5c6f8388c971c16585e8dea07d9e18f30bb04"),
}


def launcher(engine):
    if os.getenv("MUSE_ENGINE"):
        if os.environ["MUSE_ENGINE"] != engine:
            raise ValueError("Muse engine mismatch")
        return "scripts/muse/start.sh"
    if os.getenv("NEMO_PROFILE"):
        return "scripts/nemochonk/start.sh"
    if engine in ARCHIVED:
        return f"scripts/{engine}/archive/{ARCHIVED[engine]}/start.sh"
    return f"scripts/{engine}/start.sh"


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n")


def rows(path):
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def run(*cmd, **kwargs):
    sp.run(cmd, check=True, **kwargs)


def gpu_clients_idle():
    """Allow the read-only nvtop monitor while rejecting other GPU clients."""
    for device in ["/dev/kfd", *Path("/dev/dri").glob("render*")]:
        result = sp.run(["fuser", device], capture_output=True, text=True, check=False)
        if result.returncode == 1 and not result.stderr and not result.stdout:
            continue
        if result.returncode or not result.stdout.strip() or device == "/dev/kfd":
            return False
        for pid in result.stdout.split():
            if not pid.isdigit() or Path(f"/proc/{pid}/exe").resolve() != Path("/usr/bin/nvtop"):
                return False
    return True


def unoccupied():
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 18088))


@contextlib.contextmanager
def endpoint(engine, phase, out, attached):
    proc = None
    with (out / "server.log").open("w") as log:
        if not attached:
            unoccupied()
            proc = sp.Popen(
                [launcher(engine), phase],
                env=dict(os.environ, OUT=str(out)),
                stdout=log,
                stderr=sp.STDOUT,
                start_new_session=True,
            )
        try:
            if phase == "agents":
                # The native client performs readiness on the private engine socket.
                for _ in range(120):
                    cid = out / "cid"
                    if proc.poll() is not None:
                        raise RuntimeError(f"startup failed: {out}/server.log")
                    if (
                        cid.exists()
                        and cid.read_text().strip()
                        and not sp.run(
                            ["podman", "exec", cid.read_text().strip(), "true"],
                            check=False,
                            stderr=log,
                        ).returncode
                    ):
                        yield cid.read_text().strip()
                        return
                    time.sleep(1)
                raise TimeoutError("no managed agent container")
            for _ in range(1 if attached else 900):
                if proc and proc.poll() is not None:
                    raise RuntimeError(f"startup failed: {out}/server.log")
                try:
                    with urllib.request.urlopen(BASE + "/v1/models", timeout=5) as r:
                        models = json.load(r)
                        models_status = r.status
                    if models.get("data"):
                        break
                except (OSError, ValueError):
                    pass
                time.sleep(2)
            else:
                raise TimeoutError("no model available on " + BASE)
            write(out / "models.json", models)
            advertised = [item.get("id") for item in models["data"]]
            if os.getenv("MUSE_ENGINE"):
                from muse import MODEL

                if advertised != [MODEL]:
                    raise RuntimeError(f"expected only {MODEL}, got {advertised}")
            elif engine == "alternatives":
                if advertised != [os.environ["ALT_MODEL"]]:
                    raise RuntimeError(f"Unexpected model {advertised}")
            elif engine == "htr":
                if advertised != ["deepseek-v4.1-flash"]:
                    raise RuntimeError(f"Unexpected HTR model {advertised}")
            elif engine == "hy41":
                if advertised != ["Hy4.1-flash-FITQ2"]:
                    raise RuntimeError(f"Unexpected WarpGrid model {advertised}")
            elif engine == "flash-next":
                stock = "qwen3.8-flash-next"
                if advertised[0] != stock or set(advertised) - {
                    stock,
                    stock + "-prime",
                }:
                    raise RuntimeError(f"Expected stock Flash-Next, got {advertised}")
            elif engine == "flash":
                expected = "mistral-5-flash-422b-" + os.environ["FLASH_PROFILE"]
                if advertised != [expected]:
                    raise RuntimeError(f"expected only {expected}, got {advertised}")
            elif os.getenv("NEMO_PROFILE"):
                prime_alias = (
                    engine == "crucible"
                    and models.get("crucible_version") == "0.63.0"
                    and advertised == [NEMO, NEMO + "-prime"]
                )
                if advertised != [NEMO] and not prime_alias:
                    raise RuntimeError(f"unexpected NemoChonk models {advertised}")
            elif "muse-glimmer" in str(advertised[0]).lower():
                raise RuntimeError("Muse requires its own driver")
            elif "nemochonk" in str(advertised[0]).lower():
                raise RuntimeError("NemoChonk requires --nemo")
            if proc:
                time.sleep(3)
                if proc.poll() is not None:
                    raise RuntimeError("engine exited during startup")
            if engine == "htr" and proc:
                ready = (out / "server.log").read_text(errors="replace")
                if not any(
                    "Engine ready" in line and "layers=40 " in line
                    and "dspark=ON" in line and "engram=ON" in line
                    for line in ready.splitlines()
                ):
                    raise RuntimeError("Missing complete HTR model, draft or Engram")
            # Some servers advertise their model before the worker is loaded.
            for _ in range(360):
                if proc and proc.poll() is not None:
                    raise RuntimeError(f"worker failed to start: {out}/server.log")
                try:
                    with urllib.request.urlopen(
                        BASE + "/health", timeout=5
                    ) as response:
                        health_status = response.status
                        if health_status == 200:
                            break
                except urllib.error.HTTPError as error:
                    health_status = error.code
                    if error.code in (404, 405) and engine != "libosmos":
                        break
                except OSError:
                    pass
                time.sleep(2)
            else:
                raise TimeoutError("worker failed its readiness check")
            write(
                out / "health.json",
                {
                    "base": BASE,
                    "model": models["data"][0]["id"],
                    "models_status": models_status,
                    "health_status": health_status,
                    "readiness": "health" if health_status == 200 else "models-only",
                },
            )
            yield models["data"][0]["id"]
        finally:
            if proc and proc.poll() is None:
                cid = out / "cid"
                if cid.exists() and cid.read_text().strip():
                    sp.run(
                        ["podman", "stop", "-t", "15", cid.read_text().strip()],
                        check=False,
                        stdout=log,
                        stderr=log,
                    )
                if proc.poll() is None:
                    with contextlib.suppress(ProcessLookupError):
                        os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(30)
                except sp.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()


def extra(engine, mode):
    if os.getenv("MUSE_ENGINE"):
        from muse import options

        return options(engine)
    cold = {"cache_control": "bypass"} if engine == "crucible" and os.getenv("VERSION") == "0.63.0" else {}
    if engine == "flash" or os.getenv("NEMO_PROFILE"):
        options = {"reasoning_effort": "low", "top_p": 1, "top_k": 1}
        if engine == "fastasfuck":
            # FAF reserves answer space even on the 16-token warm-up. Leave
            # the full generation budget available, as on Loom.
            options["chat_template_kwargs"] = {"thinking_budget": 1024}
        return {**options, **cold}
    if engine == "libstrix":
        return {}
    if engine == "crucible":
        return {"spec": 0 if mode == "ar" else 7, "presence_penalty": 0, **cold}
    if engine == "halogen" and mode == "ar":
        return {"cache_prompt": False, "drafter": "serial"}
    if engine == "loom":
        return {"presence_penalty": 0}
    if engine == "libosmos":
        return {"chat_template_kwargs": {"enable_thinking": False}}
    return {"cache_prompt": False}


def cached_tokens(row):
    info = row.get("result", row)
    usage = info.get("usage") or {}
    counts = (
        row.get("cached"),
        usage.get("cached_tokens"),
        (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
        (info.get("timings") or {}).get("cache_n"),
    )
    reported = [n for n in counts if n is not None]
    if any(type(n) is not int or n < 0 for n in reported):
        raise ValueError(f"invalid cached token counts: {reported}")
    # A zero in one field must not hide a cache hit in another.
    return max(reported, default=None)


SPEED_REPEATS = 3


def speed(engine, mode, out, attached, repeats, short):
    client = os.environ["NEXT_ENGINE"] if engine == "flash-next" else engine
    if engine == "alternatives":
        client = os.environ["ALT_PROFILE"]
    path = out / "speed.jsonl"
    groups = {}
    for index in range(1, repeats + 1):
        # Flash-Next shares prefix checkpoints across sizes even with the
        # host snapshot cache disabled. Give each size its own cold server.
        isolate = engine == "flash-next" and client == "crucible" and not short
        for size in ("4k", "32k", "128k") if isolate else ("",):
            trial = out / (f"run-{index}-{size}" if size else f"run-{index}")
            trial.mkdir()
            if isolate:
                # The driver may still be releasing the previous HIP arena
                # after the worker exits. Wait before the next UMA fit check.
                for _ in range(90):
                    if (
                        int(
                            Path(
                                "/sys/class/drm/card0/device/mem_info_gtt_used"
                            ).read_text()
                        )
                        < 2**30
                    ):
                        break
                    time.sleep(1)
                else:
                    raise RuntimeError("Previous GPU allocation still resident")
                time.sleep(3)
            # FAF closes streamed connections without address reuse. Wait for
            # TIME_WAIT sockets between launches, never interfere with a listener.
            if engine == "alternatives" and client == "faf":
                for _ in range(75):
                    try:
                        unoccupied()
                        break
                    except OSError:
                        time.sleep(1)
            with endpoint(engine, "speed", trial, attached) as model:
                run(
                    PY,
                    "scripts/common/bench-speed.py",
                    out,
                    "--model",
                    model,
                    "--engine",
                    client,
                    "--base",
                    BASE,
                    "--repeat",
                    str(index),
                    *(["--short"] if short else []),
                    *(["--size", size] if size else []),
                    "--extra-json",
                    json.dumps(extra(client, mode)),
                )
        results = [r for r in rows(path) if r["repeat"] == index]
        names = [r["case"] for r in results]
        if (
            len(set(names)) != len(names)
            or len(names) != (2 if short else 6)
            or (short and set(names) != {"prose_4k", "code_4k"})
            or (groups and names != list(groups))
        ):
            raise RuntimeError(f"missing or mismatched speed requests: {path}")
        for r in results:
            if (
                engine in {"flash", "flash-next", "hy41", "htr", "alternatives", "crucible", "halogen"}
                or os.getenv("NEMO_PROFILE")
                or os.getenv("MUSE_ENGINE")
            ) and (r["output_tokens"] != 128 or cached_tokens(r) != 0):
                raise RuntimeError(
                    f"{r['case']}: expected 128 output tokens and zero reported cache reuse"
                )
            if short and r["output_tokens"] != 128:
                raise RuntimeError(f"{r['case']}: incomplete screening decode")
            count = cached_tokens(r)
            if engine == "libstrix":
                ids = (
                    Path("data/speed", r["case"] + ".ids")
                    .read_text()
                    .strip()
                    .strip(",")
                )
                expected = ids.count(",") + 1
                if r["input_tokens"] != expected or r["output_tokens"] != 128:
                    raise RuntimeError(f"{r['case']}: incomplete prompt or decode")
                if (
                    os.getenv("VERSION", VERSIONS[engine]) == VERSIONS[engine]
                    and count is None
                ):
                    raise RuntimeError(f"{r['case']}: missing cache usage")
            if count:
                raise RuntimeError(
                    f"{r['case']}: {count} cached tokens in cold speed test"
                )
            groups.setdefault(r["case"], []).append(r)

    summary = []
    for case, samples in groups.items():
        counts = [cached_tokens(r) for r in samples]
        item = {
            "case": case,
            "timing": "client",
            "runs": repeats,
            "cached": 0 if all(n == 0 for n in counts) else None,
            "text_match": len({r["text"] for r in samples}) == 1,
        }
        for key in ("prefill_tps", "decode_tps"):
            values = [r[key] for r in samples]
            item[key] = statistics.median(values)
            item[key + "_range"] = [min(values), max(values)]
        summary.append(item)
    write(out / "summary.json", summary)


def compare_speed(engine, paths):
    previous = None
    tables = []
    for path in paths:
        meta = json.loads((path / "run.json").read_text())
        if meta["engine"] != engine or meta["phases"].get("speed") != "complete":
            raise ValueError(f"expected a completed {engine} speed run in {path}")
        config = (
            meta.get("model", QWEN),
            meta.get("profile"),
            meta["mode"],
            meta["options"].get("QUANT"),
            meta["options"].get("PRESET"),
            meta["options"].get("FULL_HEAD"),
            meta["options"].get("HALOGEN_DF2_FILE", "none"),
            meta["options"].get("KV", "fp8") if engine == "libstrix" else None,
        )
        if previous is not None and config != previous:
            raise ValueError("speed configurations differ")
        previous = config
        table = json.loads((path / "speed/summary.json").read_text())
        if not table or any(
            r.get("timing") != "client" or r.get("runs", 0) < 3 for r in table
        ):
            raise ValueError("comparison requires repeated client-timed measurements")
        tables.append({r["case"]: r for r in table})
    old, new = tables
    if old.keys() != new.keys():
        raise ValueError("speed fixtures differ")
    for case, baseline in old.items():
        change = {"case": case}
        for key in ("prefill_tps", "decode_tps"):
            lo, hi = baseline[key + "_range"]
            low, high = new[case][key + "_range"]
            change[key] = {
                "change_pct": 100 * (new[case][key] / baseline[key] - 1),
                "ranges_overlap": low <= hi and lo <= high,
            }
        print(json.dumps(change))


def read_sensor(path):
    try:
        return path.read_text().strip()
    except OSError:
        return None


def smu_limits(root=Path("/sys/kernel/ryzen_smu_drv")):
    """Read only the Strix Halo layout verified against RyzenAdj v0.19.0 lib/api.c."""
    try:
        version = (root / "pm_table_version").read_bytes()
        if version != struct.pack("<I", 0x64020C):
            return {}, None
        data = (root / "pm_table").read_bytes()
    except OSError:
        return {}, None
    if len(data) != 0xE50:
        return {}, None

    def limit(offset):
        value = struct.unpack_from("<f", data, offset)[0]
        return value if math.isfinite(value) and value > 0 else None

    # Each limit is followed by a live reading, which is not a configured cap.
    offsets = {"stapm": 0x00, "fast_ppt": 0x08, "slow_ppt": 0x10, "apu_slow_ppt": 0x18}
    return {key: limit(offset) for key, offset in offsets.items()}, limit(0x58)


def power_state():
    cpu = Path("/sys/devices/system/cpu/cpufreq/policy0")
    profile = read_sensor(Path("/sys/firmware/acpi/platform_profile"))
    with contextlib.suppress(OSError, sp.SubprocessError):
        profile = (
            sp.check_output(
                ["powerprofilesctl", "get"], text=True, timeout=2, stderr=sp.DEVNULL
            ).strip()
            or profile
        )
    limits, core_limit = smu_limits()
    smu_table = "0x64020c" if limits else None
    for pattern in (
        "class/hwmon/hwmon*/power*_cap",
        "class/powercap/*/constraint_*_power_limit_uw",
    ):
        for path in Path("/sys").glob(pattern):
            value = read_sensor(path)
            if value and value.isdigit():
                limits[f"{path.parent.name}/{path.name}"] = int(value) / 1e6
    return {
        "profile": profile,
        "governor": read_sensor(cpu / "scaling_governor"),
        "energy_preference": read_sensor(cpu / "energy_performance_preference"),
        "power_limits_w": limits or None,
        "ryzen_smu_pm_table": smu_table,
        "core_temp_limit_c": core_limit,
    }


@contextlib.contextmanager
def telemetry(dest, meta):
    sensors = {}
    for chip in Path("/sys/class/hwmon").glob("hwmon*"):
        name = read_sensor(chip / "name")
        if name not in ("amdgpu", "k10temp", "zenpower"):
            continue
        for pattern, unit, scale in (
            ("temp*_input", "C", 1000),
            ("freq*_input", "MHz", 1e6),
            ("power*_input", "W", 1e6),
            ("power*_average", "W", 1e6),
        ):
            for path in chip.glob(pattern):
                label = read_sensor(chip / (path.name.split("_")[0] + "_label")) or ""
                sensors[f"{name}.{chip.name}.{path.name}.{label}.{unit}"] = path, scale
    state = meta["telemetry"] = {
        "start": power_state(),
        "interval_s": 1,
        "samples": 0,
        "kernel": os.uname().release,
        "amdgpu_version": read_sensor(Path("/sys/module/amdgpu/version")),
    }
    ranges = {}
    stop = threading.Event()
    with (dest / "telemetry.jsonl").open("x", buffering=1) as log:

        def sample():
            values = {}
            for key, (path, scale) in sensors.items():
                with contextlib.suppress(ValueError):
                    value = int(read_sensor(path) or "") / scale
                    values[key] = value
                    lo, hi = ranges.get(key, [value, value])
                    ranges[key] = [min(lo, value), max(hi, value)]
            print(
                json.dumps(
                    {
                        "time_utc": datetime.datetime.now(datetime.UTC).isoformat(),
                        "values": values,
                    }
                ),
                file=log,
            )
            state["samples"] += 1

        def monitor():
            while not stop.wait(1):
                sample()

        sample()
        worker = threading.Thread(target=monitor)
        worker.start()
        try:
            yield
        finally:
            stop.set()
            worker.join()
            sample()
            state["ranges"] = ranges
            state["end"] = power_state()


def waves(engine, mode, out, model):
    api = {
        "loom": "chat-raw",
        "brane": "chat-raw",
        "strix-qwen4": "chat-raw",
        "libosmos": "chat",
    }.get(engine, "raw")
    if os.getenv("NEMO_PROFILE") or os.getenv("MUSE_ENGINE"):
        api = "chat"
    path = out / "waves.jsonl"
    run(
        PY,
        "scripts/common/run.py",
        "--base",
        BASE,
        "--model",
        model,
        "--engine",
        engine,
        "--mode",
        mode,
        "--api",
        api,
        "--waves",
        "ABCDEFGH"[: {4: 6, 8: 7, 16: 8}[int(os.getenv("WAVE_MAX", "16"))]],
        *(
            ["--continuation", os.environ["WAVE_PROFILE"]]
            if os.getenv("WAVE_PROFILE", "short") != "short"
            else []
        ),
        "--out",
        path,
        "--extra-json",
        json.dumps(extra(engine, mode)),
    )
    with (out / "scores.jsonl").open("w") as f:
        run(PY, "scripts/common/scores.py", path, stdout=f)

    if engine == "libstrix" and os.getenv("VERSION", "0.3.4") in ("0.3.3", "0.3.4"):
        with (out / "spec-speed.jsonl").open("w") as f:
            run(
                PY,
                "scripts/libstrix/spec.py",
                env=dict(os.environ, STRIX_TEST_PORT="18088"),
                stdout=f,
            )


def offline(engine, mode, out):
    raw = out / "raw.jsonl"
    work = out / "work"
    if engine == "halogen":
        run(
            PY,
            "scripts/halogen/offline.py",
            "--work",
            work,
            "--out-dir",
            out,
            "--budget-seconds",
            "86400",
        )
        return {
            f"halogen-{c}": out / f"kld-halogen-chunk{c}-raw.jsonl" for c in (8, 1024)
        }
    if engine == "libosmos":
        args = []
        worker = (
            Path(os.environ.get("OSMOS_SRC", ROOT / ".cache/libosmos-0343"))
            / "bin/kld_resident"
        )
        if worker.is_file() and os.environ.get("OSMOS_COLD") != "1":
            args = ["--resident", worker]
        if refs := os.environ.get("OSMOS_CHECK_REFS"):
            args.extend(["--check-refs", refs])
        elif args and os.getenv("OSMOS_VALIDATE") == "1":
            args.append("--check-standalone")
        run(
            PY,
            "scripts/libosmos/offline.py",
            *args,
            "--out",
            raw,
            "--work",
            work,
            "--run-json",
            out / "run.json",
            "--tool-log",
            out / "tool.log",
            "--budget-seconds",
            "86400",
        )
    elif engine == "mbufo":
        (out / "ids").mkdir()
        (out / "rows").mkdir()
        with (out / "manifest.txt").open("w") as manifest:
            for i, r in enumerate(rows(Path("data/quality.jsonl"))):
                name = f"ids/{i:04d}.txt"
                (out / name).write_text(",".join(map(str, r["ids"])) + "\n")
                print("/work/" + name, file=manifest)
        run(launcher(engine), "kld", env=dict(os.environ, OUT=str(out)))
        run(
            PY,
            "scripts/common/kld_ref.py",
            "mbufo-rows",
            "--dir",
            out / "rows",
            "--name",
            "mbufo",
            "--shape",
            "bench-dump-logits",
            "--out",
            raw,
        )
    elif engine == "loom":
        src = os.environ.get(
            "LOOM_MODEL",
            Path(os.environ["MODELS"]) / "ciruai/Qwen4-35B-A3B-Ciru-CROWN",
        )
        preset = os.environ.get(
            "PRESET",
            {"auto": "vision-mtp", "dflash2": "vision-dflash-1m-c8"}.get(
                mode, "vision-" + mode
            ),
        )
        run(
            PY,
            "scripts/loom/bench.py",
            src,
            preset,
            engine,
            out / "capture",
            "--binary",
            ROOT / ".cache/capture",
            "--mode",
            mode,
        )
        raw = out / "capture/raw.jsonl"
    return {engine: raw}


def collect(engine, mode, out, model):
    raw = out / "raw.jsonl"
    if engine == "fastasfuck":
        run(
            PY,
            "scripts/fastasfuck/collect.py",
            "--url",
            BASE,
            "--model",
            model,
            "--out",
            raw,
            "--flush",
        )
    else:
        opts = extra(engine, mode)
        args = []
        if engine == "libstrix":
            opts = {"logprobs": 20}
            args = ["--prompt-ids"]
        if engine in ("llama.cpp", "paoai", "hon6", "gfx1151", "strix-llama"):
            opts["logprobs"] = 20
        run(
            PY,
            "scripts/common/bench_kld.py",
            "collect",
            "--api",
            "completions",
            "--url",
            BASE,
            "--model",
            model,
            "--name",
            engine,
            "--out",
            raw,
            "--topk",
            "5" if engine == "superroc" else "20",
            "--extra-json",
            json.dumps(opts),
            *args,
        )
    return {engine: raw}


def score(students, out):
    def key(r):
        return r["w"], r["p"], r["off"]

    corpus = {key(r): r for r in rows(Path("data/quality.jsonl"))}
    cmd = [PY, "scripts/common/score_kld.py", "--json-out", out / "scores.json"]
    if "superroc" in students:
        cmd.extend(["--topk", "5"])
    reference = {
        key(r)
        for r in rows(Path("data/bf16/kld-bf16-raw.jsonl"))
        if len(r.get("dist") or {}) > 1 and not r.get("error")
    }
    coverage = {}
    for name, path in students.items():
        records = rows(path)
        keys = {key(r) for r in records}
        valid = [
            r for r in records if len(r.get("dist") or {}) > 1 and not r.get("error")
        ]
        if len(keys) != len(records) or not keys <= corpus.keys() or not valid:
            raise ValueError(f"{path}: duplicate, unknown or unusable rows")
        hits = sum(
            bool(token := r.get("gen", "").strip())
            and corpus[key(r)]["actual"].strip().startswith(token)
            for r in valid
        )
        coverage[name] = {
            "expected": len(corpus),
            "observed": len(records),
            "usable": len(valid),
            "hits": hits,
            "reference": len(reference),
            "matched": len(reference & {key(r) for r in valid}),
            "errors": sum(bool(r.get("error")) for r in records),
        }
        cmd.extend(["--student", f"{name}={path}"])
    write(out / "coverage.json", coverage)
    with (out / "scores.txt").open("w") as f:
        run(*cmd, stdout=f)
    if any(
        v["errors"] or v["observed"] != v["expected"] or v["matched"] != v["reference"]
        for v in coverage.values()
    ):
        raise RuntimeError("partial capture, see coverage.json and scores.txt")


def retrieval(engine, model, mode, out, multi):
    for size in ["256", "512", "1024"] if multi == "all" else [multi]:
        run(
            PY,
            "scripts/common/needle.py",
            engine,
            model,
            json.dumps(extra(engine, mode)),
            out,
            *([size] if size else []),
        )


TRIALS = ("coding", "scale1", "scale8", "soak", "reuse", "reuse64")


def main():
    os.chdir(ROOT)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__)
    profiles = VERSIONS | ARCHIVED if os.getenv("ARCHIVED_MBUFO") == "1" else VERSIONS
    parser.add_argument("engine", choices=profiles)
    parser.add_argument(
        "phase",
        choices=["speed", "tasks", "waves", "kld", "all", "needle", "agents", *TRIALS],
        default="all",
        nargs="?",
    )
    parser.add_argument(
        "--attached",
        action="store_true",
        help="use an existing server on port 18088 for one HTTP phase",
    )
    parser.add_argument(
        "--plan", action="store_true", help="show launches without starting a server"
    )
    parser.add_argument(
        "--compare-speed",
        nargs=2,
        type=Path,
        metavar=("OLD", "NEW"),
        help="compare two completed run directories without launching",
    )
    parser.add_argument(
        "--multi",
        nargs="?",
        const="all",
        choices=("all", "256", "512", "1024"),
        help="three keys at 256K, 512K and 1M in the needle phase",
    )
    parser.add_argument(
        "--short", action="store_true", help="screen speed once on 4K prose and code"
    )
    parser.add_argument("--nemo", choices=NEMO_PROFILES, help="NemoChonk Nano profile")
    args = parser.parse_args()
    os.environ.pop("NEMO_PROFILE", None)
    if args.phase == "tasks" and not args.nemo:
        parser.error("tasks requires --nemo")
    if args.nemo:
        engine, quant, revision = NEMO_PROFILES[args.nemo]
        ciru = args.nemo.startswith("ciru-")
        if ciru and args.phase not in ("speed", "kld"):
            parser.error("NemoChonk Ciru profiles support speed and kld")
        if args.engine != engine or args.attached or args.compare_speed:
            parser.error(f"{args.nemo} requires a managed {engine} launch")
        if args.phase not in ("speed", "waves", "tasks", "kld"):
            parser.error("NemoChonk supports speed, waves, tasks and kld only.")
        if os.getenv("WAVE_PROFILE", "short") != "short":
            parser.error("NemoChonk uses short chat waves")
        os.environ.update(
            NEMO_PROFILE=args.nemo,
            MODE="ar" if args.phase == "kld" else "mtp",
            QUANT=quant,
            VERSION="0.3.0+ciru.5"
            if ciru and args.phase == "speed"
            else os.environ.get("NEMO_CRUCIBLE_VERSION", NEMO_VERSIONS[engine])
            if engine == "crucible"
            else NEMO_VERSIONS[engine],
            SLOTS="1" if args.phase == "kld" else ("8" if ciru else "4"),
            WAVE_MAX="4",
        )
        if engine == "loom":
            os.environ.update(
                PRESET=f"{args.nemo[5:]}-dsa-mtp2-1m-c8"
                if ciru and args.phase == "speed"
                else "chat-1m",
                LOOM_MODEL=str(
                    Path(os.getenv("MODELS", Path.home() / "models"))
                    / "nemochonk"
                    / args.nemo
                ),
            )
        elif engine == "fastasfuck":
            os.environ["FAF_CONFIG"] = "scripts/nemochonk/faf.conf"
        print(NEMO, args.nemo, quant, revision, flush=True)
    if args.short and (args.phase != "speed" or args.compare_speed):
        parser.error("--short requires the speed phase")
    repeats = 1 if args.attached or args.short else SPEED_REPEATS
    if args.multi and (args.phase != "needle" or args.engine == "mbufo"):
        parser.error("--multi requires an active engine's needle phase")
    if args.compare_speed:
        try:
            compare_speed(args.engine, args.compare_speed)
        except (ValueError, KeyError, OSError) as error:
            parser.error(str(error))
        return
    engine = args.engine
    if args.phase == "agents" and (
        engine not in {"libosmos", "halogen"}
        or args.attached
        or (
            os.getenv("MODE") != "mtp"
            and not (engine == "halogen" and os.getenv("MODE") == "ar")
        )
    ):
        parser.error("agents requires managed libosmos MTP or Halogen AR/MTP")
    if args.phase in TRIALS and (args.attached or engine not in {"loom", "halogen"}):
        parser.error("trials need a managed Loom or Halogen server")
    mode = os.environ.setdefault("MODE", "ar")
    os.environ.setdefault("MODELS", str(Path.home() / "models"))
    if not args.nemo and engine in (
        "gufo",
        "llama.cpp",
        "paoai",
        "libstrix",
        "snailgufo",
        "ugollm",
        "strix-qwen4",
        "hon6",
        "gfx1151",
        "strix-llama",
    ):
        choices = (
            ["fp8", "int4", "fp8-ple-control"]
            if engine == "libstrix"
            else ["q4", "q8"] + ([] if engine == "paoai" else ["ud8"])
        )
        if os.environ.setdefault("QUANT", choices[0]) not in choices:
            parser.error(f"choose QUANT from {choices}")
    if engine == "libstrix":
        default_kv = (
            "auto"
            if os.getenv("VERSION", profiles[engine]) == profiles[engine]
            else "fp8"
        )
        if os.environ.setdefault("KV", default_kv) not in ("fp8", "auto"):
            parser.error("KV must be fp8 or auto")
    if engine == "mbufo" and os.environ.setdefault("KV", "q8") not in ("q8", "k8v4"):
        parser.error("KV must be q8 or k8v4")
    if engine == "loom":
        os.environ.setdefault(
            "PRESET",
            {"auto": "vision-mtp", "dflash2": "vision-dflash-1m-c8"}.get(
                mode, "vision-" + mode
            ),
        )
    if engine == "libosmos" and not args.nemo:
        version = os.getenv("VERSION", profiles[engine])
        os.environ.setdefault(
            "OSMOS_SRC", str(ROOT / ".cache" / ("libosmos-" + version.replace(".", "")))
        )
        os.environ.setdefault(
            "OSMOS_PACK", str(Path(os.environ["MODELS"]) / "osmos/qwen4-35b-a3b-fp8")
        )
    modes = {"ar", "mtp"}
    if engine in {
        "gufo",
        "crucible",
        "loom",
        "mbufo",
        "snailgufo",
        "llama.cpp",
        "gfx1151",
        "hon6",
        "strix-llama",
    }:
        modes.add("dflash2")
    if engine in {"loom", "superroc"}:
        modes.add("auto")
    if mode not in modes:
        parser.error("unsupported MODE")
    phases = ["speed", "waves", "kld"] if args.phase == "all" else [args.phase]
    if (
        "waves" in phases
        and not args.nemo
        and os.getenv("WAVE_MAX", "16") not in {"8", "16"}
    ):
        parser.error("WAVE_MAX must be 8 or 16")
    workload = os.getenv("WAVE_PROFILE", "short")
    if (
        "waves" in phases
        and workload != "short"
        and (
            workload not in {"32k", "control"}
            or os.getenv("WAVE_MAX") != "8"
            or engine not in {"loom", "crucible", "halogen", "gufo"}
        )
    ):
        parser.error(
            "WAVE_PROFILE must be short, or 32k/control with WAVE_MAX=8 and Loom, Crucible, Gufo or Halogen"
        )
    current = os.getenv("VERSION", profiles[engine]) == profiles[engine]
    supports_v2 = engine in V2_ENGINES and (
        current or (engine, os.getenv("VERSION")) in {("crucible", "0.63.0"), ("halogen", "0.27.0")}
    )
    protocol = os.getenv("KLD_VERSION", "v2" if supports_v2 else "v1")
    nano_kl = bool(args.nemo and args.phase == "kld")
    if nano_kl:
        protocol = "nano-native-v2"
    v2 = "kld" in phases and protocol == "v2"
    if "kld" in phases and not nano_kl and protocol not in ("v1", "v2"):
        parser.error("KLD_VERSION must be v1 or v2")
    if (
        "kld" in phases
        and protocol == "v1"
        and engine in {"brane", "strix-qwen4", "abyss", "ugollm", "strix-lab"}
    ):
        parser.error("this native adapter supports KLD v2 only")
    if v2 and not supports_v2:
        parser.error("no v2 exporter for this engine version")
    if args.attached and v2:
        parser.error(
            "v2 requires managed capture. Use KLD_VERSION=v1 for legacy HTTP scoring"
        )
    if args.attached and (
        len(phases) > 1 or (engine in OFFLINE and args.phase == "kld")
    ):
        parser.error("--attached requires one HTTP phase")
    if args.phase == "needle" and engine not in (
        "gufo",
        "halogen",
        "crucible",
        "mbufo",
        "paoai",
        "loom",
        "libosmos",
        "libstrix",
        "fastasfuck",
    ):
        parser.error("no retrieval fixture for this engine")
    if (
        args.phase == "needle"
        and engine == "crucible"
        and (mode != "ar" or args.attached)
    ):
        parser.error("Crucible retrieval requires native AR")
    if args.plan:
        if args.multi:
            print(
                "Three keys at 10%, 50%, 90% in "
                + (
                    "256K, 512K and 1M contexts"
                    if args.multi == "all"
                    else args.multi + "K context"
                ),
                flush=True,
            )
        for phase in phases:
            if phase == "kld":
                print(f"{engine} KLD {protocol}", flush=True)
                if nano_kl:
                    print(
                        "Native MXFP4 reference, full KL and top-200 + tail, 20 windows, 10240 positions"
                    )
                    continue
                if v2:
                    print("Full logits, 20 windows, 10240 positions, Transformers BF16")
                    if engine == "libstrix":
                        run(
                            launcher(engine),
                            phase,
                            env=dict(os.environ, PLAN="1", MODE="ar"),
                        )
                    continue
            if phase == "agents":
                print(
                    f"{engine} native agent_bench, four lanes, eight turns, 65536 context, seed 1"
                )
                if engine == "halogen":
                    run(launcher(engine), phase, env=dict(os.environ, PLAN="1"))
            elif phase == "needle" and engine == "crucible":
                print("crucible-qwen4 gen --ids-file (native retrieval)")
            elif phase == "speed":
                print(
                    "Client timing, one warm-up per suite,",
                    "4K prose and code only," if args.short else "all six cases,",
                    "1 attached suite"
                    if args.attached
                    else "1 launch"
                    if args.short
                    else f"{repeats} independent launches",
                    flush=True,
                )
                if not args.attached:
                    run(launcher(engine), phase, env=dict(os.environ, PLAN="1"))
            elif phase == "kld" and engine in OFFLINE:
                print(engine, "native KLD")
            else:
                run(launcher(engine), phase, env=dict(os.environ, PLAN="1"))
        return
    with (ROOT / "results/.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        dest = (
            ROOT
            / "results"
            / (
                "simulation"
                if os.getenv("TEST_RUN")
                else Path("nemochonk", args.nemo)
                if args.nemo
                else engine
            )
            / datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S.%fZ")
        )
        dest.mkdir(parents=True)
        print(dest, flush=True)
        meta = {
            "model": NEMO if args.nemo else QWEN,
            **(
                {"profile": args.nemo, "revision": revision, "reasoning_effort": "low"}
                if args.nemo
                else {}
            ),
            "engine": engine,
            "version": os.getenv("VERSION", profiles[engine]),
            "mode": mode,
            "attached": args.attached,
            "options": {
                k: os.environ[k]
                for k in (
                    "QUANT",
                    "SLOTS",
                    "WAVE_MAX",
                    "WAVE_PROFILE",
                    "KV",
                    "PRESET",
                    "LOOM_MODEL",
                    "HALOGEN_IMAGE",
                    "HALOGEN_DF2_FILE",
                    "MODELS",
                    "COMPACT",
                    "FIXED",
                    "SMALL_PREFILL",
                    "FULL_HEAD",
                    "CRUCIBLE_BIN",
                    "CRUCIBLE_MODEL",
                    "LLAMA_SERVER",
                    "MBUFO_BIN",
                    "HALOGEN_MODELS",
                    "OSMOS_PACK",
                    "OSMOS_SRC",
                    "OSMOS_COLD",
                    "OSMOS_VALIDATE",
                    "FAF_CONFIG",
                )
                if k in os.environ
            },
            "phases": {},
            "multi_needle": args.multi,
            "kld_version": protocol if "kld" in phases else None,
            "speed_protocol": {
                "timing": "client",
                "repeats": repeats,
                **({"short": True} if args.short else {}),
                "warmup_requests_per_suite": 1,
                **({"chunk": 8191} if args.nemo == "faf" else {}),
                **(
                    {"prefix_cache_capacity": 0, "session_cache_capacity": 0}
                    if args.nemo and engine == "loom"
                    else {}
                ),
            }
            if "speed" in phases
            else None,
        }
        if nano_kl:
            meta.pop("reasoning_effort")
            meta["options"] = {
                k: meta["options"][k]
                for k in ("QUANT", "SLOTS", "PRESET")
                if k in meta["options"]
            }
        try:
            with telemetry(dest, meta):
                for phase in phases:
                    out = dest / phase
                    out.mkdir()
                    meta["phases"][phase] = "running"
                    write(dest / "run.json", meta)
                    try:
                        if phase == "agents" and engine == "halogen":
                            with (
                                endpoint(engine, phase, out, False) as cid,
                                (out / "client.log").open("w") as log,
                            ):
                                run(
                                    PY,
                                    "scripts/halogen/agents.py",
                                    out,
                                    cid,
                                    stdout=log,
                                    stderr=sp.STDOUT,
                                )
                        elif phase == "agents":
                            unoccupied()
                            with (out / "server.log").open("w") as log:
                                run(
                                    PY,
                                    "scripts/libosmos/agents.py",
                                    out,
                                    stdout=log,
                                    stderr=sp.STDOUT,
                                )
                        elif phase == "needle" and engine == "crucible":
                            unoccupied()
                            retrieval(engine, "bench", mode, out, args.multi)
                        elif phase == "speed":
                            speed(engine, mode, out, args.attached, repeats, args.short)
                        elif nano_kl:
                            unoccupied()
                            run(
                                os.getenv("KLD_PYTHON", ".cache/kld-env/bin/python"),
                                "scripts/nemochonk/kld/run.py",
                                args.nemo,
                                out,
                            )
                        elif phase == "kld" and v2:
                            python = os.getenv(
                                "KLD_PYTHON", ".cache/kld-env/bin/python"
                            )
                            if not Path(python).is_file():
                                raise RuntimeError(
                                    "Set KLD_PYTHON to the reference interpreter. See scripts/reference/README.md"
                                )
                            run(
                                python,
                                "scripts/reference/student.py",
                                engine,
                                out,
                                str(lock.fileno()),
                                pass_fds=(lock.fileno(),),
                                env=dict(
                                    os.environ,
                                    OMP_NUM_THREADS="4",
                                    MODE=mode if engine == "loom" else "ar",
                                ),
                            )
                        elif phase == "kld" and engine in OFFLINE:
                            unoccupied()
                            students = offline(engine, mode, out)
                        else:
                            with endpoint(engine, phase, out, args.attached) as model:
                                if phase == "tasks":
                                    from nano import tasks

                                    tasks(BASE, model, out, extra(engine, mode))
                                elif phase in TRIALS:
                                    run(
                                        PY,
                                        "scripts/common/trials.py",
                                        phase,
                                        engine,
                                        mode,
                                        model,
                                        out,
                                    )
                                elif phase == "needle":
                                    retrieval(engine, model, mode, out, args.multi)
                                elif phase == "kld":
                                    students = collect(engine, mode, out, model)
                                else:
                                    waves(engine, mode, out, model)
                        if phase == "kld" and not v2 and not nano_kl:
                            score(students, out)
                        meta["phases"][phase] = "complete"
                    except (
                        OSError,
                        RuntimeError,
                        ValueError,
                        sp.CalledProcessError,
                    ) as e:
                        meta["phases"][phase] = str(e)
                        print(phase, e, file=sys.stderr)
                    finally:
                        write(dest / "run.json", meta)
        finally:
            write(dest / "run.json", meta)
        if any(s != "complete" for s in meta["phases"].values()):
            sys.exit(1)


if __name__ == "__main__":
    main()
