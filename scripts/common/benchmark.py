"""Manage one engine at a time, retaining independent artifacts for each phase."""

import argparse
import contextlib
import datetime
import fcntl
import json
import os
import signal
import socket
import subprocess as sp
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "http://127.0.0.1:18088"
PY = sys.executable
VERSIONS = {
    "crucible": "0.44.25",
    "gufo": "0.42.0",
    "halogen": "0.23.4",
    "loom": "0.3.0",
    "libstrix": "0.3.4",
    "libosmos": "0.29.3",
    "llama.cpp": "1.1.1",
    "paoai": "2.2.0",
    "fastasfuck": "1.8.0",
}
ARCHIVED = {"mbufo": "0.48.0"}
OFFLINE = {"libosmos", "mbufo", "loom", "halogen"}


def launcher(engine):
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
            if proc:
                time.sleep(3)
                if proc.poll() is not None:
                    raise RuntimeError("engine exited during startup")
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
    if engine == "crucible":
        return {"spec": 0 if mode == "ar" else 7, "presence_penalty": 0}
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


def speed(engine, mode, out, model):
    path = out / "speed.jsonl"
    if engine in ("loom", "fastasfuck"):
        run(
            PY,
            "scripts/common/chat.py",
            "suite",
            path,
            env=dict(os.environ, BASE=BASE, MODEL=model),
        )
    elif engine == "libosmos":
        run(PY, "scripts/libosmos/speed.py", "suite", path)
    elif engine == "libstrix":
        run(PY, "scripts/libstrix/short.py", model, path)
    else:
        run(
            PY,
            "scripts/common/bench-speed.py",
            path,
            "--model",
            model,
            "--extra-json",
            json.dumps(extra(engine, mode)),
        )
    results = rows(path)
    if len(results) != (2 if engine == "libstrix" else 6) or any(
        r.get("error") for r in results
    ):
        raise RuntimeError(f"missing or failed speed requests: {path}")
    for r in results:
        r["cached"] = cached_tokens(r)
        if r["cached"]:
            case = r.get("case") or r.get("name")
            raise RuntimeError(f"{case}: {r['cached']} cached tokens in cold speed test")
        if "result" in r:
            info = r["result"]
            if not info.get("decode_wall") or not info.get("usage"):
                raise RuntimeError("incomplete stream")
            r["decode_tps"] = (info["usage"]["completion_tokens"] - 1) / info[
                "decode_wall"
            ]
            r["prefill_tps"] = r["expected_tokens"] / info["ttft"]
        if "timings" in r and r.get("timings"):
            r.setdefault("prefill_tps", r["timings"].get("prompt_per_second"))
            r.setdefault("decode_tps", r["timings"].get("predicted_per_second"))
    write(out / "summary.json", results)


def waves(engine, mode, out, model):
    api = {"loom": "chat-raw", "libosmos": "chat"}.get(engine, "raw")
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
        "ABCDEFGH",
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
            Path(os.environ.get("OSMOS_SRC", ROOT / ".cache/libosmos-0293"))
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
        if engine in ("llama.cpp", "paoai"):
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
            "20",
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
        coverage[name] = dict(
            expected=len(corpus),
            observed=len(records),
            usable=len(valid),
            hits=hits,
            reference=len(reference),
            matched=len(reference & {key(r) for r in valid}),
            errors=sum(bool(r.get("error")) for r in records),
        )
        cmd.extend(["--student", f"{name}={path}"])
    write(out / "coverage.json", coverage)
    with (out / "scores.txt").open("w") as f:
        run(*cmd, stdout=f)
    if any(
        v["errors"] or v["observed"] != v["expected"] or v["matched"] != v["reference"]
        for v in coverage.values()
    ):
        raise RuntimeError("partial capture, see coverage.json and scores.txt")


def main():
    os.chdir(ROOT)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__)
    profiles = VERSIONS | ARCHIVED if os.getenv("ARCHIVED_MBUFO") == "1" else VERSIONS
    parser.add_argument("engine", choices=profiles)
    parser.add_argument(
        "phase",
        choices=["speed", "waves", "kld", "all", "needle"],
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
    args = parser.parse_args()
    engine = args.engine
    mode = os.environ.setdefault("MODE", "ar")
    os.environ.setdefault("MODELS", str(Path.home() / "models"))
    if engine in ("gufo", "llama.cpp", "paoai", "libstrix"):
        choices = (
            ["fp8", "int4"]
            if engine == "libstrix"
            else ["q4", "q8"] + ([] if engine == "paoai" else ["ud8"])
        )
        if os.environ.setdefault("QUANT", choices[0]) not in choices:
            parser.error(f"choose QUANT from {choices}")
    if engine == "mbufo" and os.environ.setdefault("KV", "q8") not in ("q8", "k8v4"):
        parser.error("KV must be q8 or k8v4")
    if engine == "loom":
        os.environ.setdefault(
            "PRESET",
            {"auto": "vision-mtp", "dflash2": "vision-dflash-1m-c8"}.get(
                mode, "vision-" + mode
            ),
        )
    if engine == "libosmos":
        os.environ.setdefault(
            "OSMOS_PACK", str(Path(os.environ["MODELS"]) / "osmos/qwen4-35b-a3b-fp8")
        )
    if mode not in (
        ["ar", "mtp", "dflash2"] + (["auto"] if engine == "loom" else [])
        if engine in ["gufo", "crucible", "loom", "mbufo"]
        else ["ar", "mtp"]
    ):
        parser.error("unsupported MODE")
    phases = ["speed", "waves", "kld"] if args.phase == "all" else [args.phase]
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
        for phase in phases:
            if phase == "needle" and engine == "crucible":
                print("crucible-qwen4 gen --ids-file (native retrieval)")
            elif phase == "speed" and engine == "crucible" and not args.attached:
                print("crucible-qwen4 gen --jobs (native speed)")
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
            / ("simulation" if os.getenv("TEST_RUN") else engine)
            / datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        )
        dest.mkdir(parents=True)
        print(dest, flush=True)
        meta = {
            "engine": engine,
            "version": os.getenv("VERSION", profiles[engine]),
            "mode": mode,
            "attached": args.attached,
            "options": {
                k: os.environ[k]
                for k in (
                    "QUANT",
                    "SLOTS",
                    "KV",
                    "PRESET",
                    "LOOM_MODEL",
                    "HALOGEN_IMAGE",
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
        }
        for phase in phases:
            out = dest / phase
            out.mkdir()
            meta["phases"][phase] = "running"
            write(dest / "run.json", meta)
            try:
                if phase == "needle" and engine == "crucible":
                    unoccupied()
                    run(PY, "scripts/common/needle.py", engine, "bench", "{}", out)
                elif phase == "speed" and engine == "crucible" and not args.attached:
                    unoccupied()
                    run(PY, "scripts/crucible/speed.py", out)
                elif phase == "kld" and engine in OFFLINE:
                    unoccupied()
                    students = offline(engine, mode, out)
                else:
                    with endpoint(engine, phase, out, args.attached) as model:
                        if phase == "needle":
                            run(
                                PY,
                                "scripts/common/needle.py",
                                engine,
                                model,
                                json.dumps(extra(engine, mode)),
                                out,
                            )
                        elif phase == "kld":
                            students = collect(engine, mode, out, model)
                        else:
                            (speed if phase == "speed" else waves)(
                                engine, mode, out, model
                            )
                if phase == "kld":
                    score(students, out)
                meta["phases"][phase] = "complete"
            except (OSError, RuntimeError, ValueError, sp.CalledProcessError) as e:
                meta["phases"][phase] = str(e)
                print(phase, e, file=sys.stderr)
            finally:
                write(dest / "run.json", meta)
        if any(s != "complete" for s in meta["phases"].values()):
            sys.exit(1)


if __name__ == "__main__":
    main()
