"""Run one GPU-only Halogen checkpoint phase with the shared cold benchmark."""

import argparse
import datetime
import fcntl
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import benchmark as b

IMAGE = "ghcr.io/peonist-ai/halogen-flash-server@sha256:123162a2b7fb97091807e8e707214c8c52a514b05952e88b9aa6f7f38526bdc7"
PACKS = {
    "ht5": (
        "Qwen4-35B-A3B",
        "qwen4-35b-a3b-ht5",
        "fd3eb2fa8060e78ecc55b1cba819785bb6c047a1",
        "qwen4-35b-a3b-ht5.hgn",
    ),
    "dense": (
        "Qwen3.8-27B",
        "qwen3.8-27b-ht4",
        "fe09c73384f8a30ade062ca6e01f41fbd91405c2",
        "qwen38-27b-ht4.hgn",
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", choices=PACKS)
    parser.add_argument("mode", choices=["ar", "mtp", "dflash2"])
    parser.add_argument("phase", choices=["speed", "waves", "kld"])
    parser.add_argument("--short", action="store_true")
    parser.add_argument("--plan", action="store_true")
    a = parser.parse_args()
    if a.short and a.phase != "speed":
        parser.error("short is for speed only")
    if a.pack == "dense" and a.mode == "dflash2":
        parser.error("no dense DFlash2")
    if a.phase == "kld" and (a.pack != "ht5" or a.mode != "ar"):
        parser.error("only the Qwen4 target has a matching reference")
    model, pack, revision, ckpt = PACKS[a.pack]
    root = Path(
        os.environ.get("HALOGEN_MODELS", Path.home() / "models/halogen" / pack)
    ).resolve()
    for key in ("NEMO_PROFILE", "MUSE_ENGINE", "PLAN", "HALOGEN_DF2_FILE"):
        os.environ.pop(key, None)
    slots = 8 if a.phase == "waves" else 1
    os.environ.update(
        HALOGEN_IMAGE=IMAGE,
        HALOGEN_MODELS=str(root),
        HALOGEN_BENCH_PACK=a.pack,
        HALOGEN_BENCH_MODE=a.mode,
        MODE="ar" if a.mode == "ar" else "mtp",
        SLOTS=str(slots),
        WAVE_MAX="8",
        WAVE_PROFILE="short",
    )
    if a.plan:
        if a.phase == "kld":
            print("Qwen4 HT5 offline KL v2")
        else:
            b.run("scripts/halogen/start.sh", "--plan", a.phase)
        return
    if not (root / ckpt).is_file():
        raise FileNotFoundError(root / ckpt)
    with Path("results/.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        b.unoccupied()
        if (
            not b.gpu_clients_idle()
            or max(
                int(p.read_text())
                for p in Path("/sys/class/drm").glob("card*/device/gpu_busy_percent")
            )
            > 5
        ):
            raise RuntimeError("GPU busy")
        base = (
            Path("results/halogen")
            if a.pack == "ht5"
            else Path("results/qwen3.8-27b/halogen")
        )
        dest = base / datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S.%fZ")
        out = dest / a.phase
        out.mkdir(parents=True)
        print(dest, flush=True)
        meta = {
            "model": model,
            "attached": False,
            "engine": "halogen",
            "version": "0.27.1",
            "mode": a.mode,
            "repository": "peonist-ai/halogen-" + pack,
            "revision": revision,
            "options": {
                "QUANT": "ht5" if a.pack == "ht5" else "ht4",
                "HALOGEN_IMAGE": IMAGE,
                "checkpoint": ckpt,
                "prompt_cache": 0,
                "slots": slots,
                "context": 262144,
            },
            "phases": {a.phase: "running"},
        }
        if a.phase == "speed":
            meta["speed_protocol"] = {
                "timing": "client",
                "repeats": 1 if a.short else 3,
                "short": a.short,
                "warmup_requests_per_suite": 1,
            }
        if a.phase == "kld":
            meta["kld_version"] = "v2"
        b.write(dest / "run.json", meta)
        try:
            with b.telemetry(dest, meta):
                if a.phase == "speed":
                    b.speed(
                        "halogen",
                        a.mode,
                        out,
                        False,
                        meta["speed_protocol"]["repeats"],
                        a.short,
                    )
                    for r in b.rows(out / "speed.jsonl"):
                        if bool(r.get("draft_tokens")) != (a.mode != "ar"):
                            raise ValueError(
                                f"Unexpected drafting statistics for {r['case']}"
                            )
                elif a.phase == "waves":
                    with b.endpoint("halogen", "waves", out, False) as served:
                        b.waves("halogen", a.mode, out, served)
                    if any(
                        b.cached_tokens(r) != 0
                        for wave in b.rows(out / "waves.jsonl")
                        for r in wave["requests"]
                    ):
                        raise ValueError("Expected zero cache reuse")
                else:
                    b.run(
                        ".cache/kld-env/bin/python",
                        "scripts/reference/student.py",
                        "halogen",
                        out,
                        str(lock.fileno()),
                        pass_fds=(lock.fileno(),),
                        env=dict(os.environ, OMP_NUM_THREADS="4"),
                    )
            meta["phases"][a.phase] = "complete"
        except BaseException as e:
            meta["phases"][a.phase] = "failed"
            meta["error"] = str(e)
            raise
        finally:
            b.write(dest / "run.json", meta)


if __name__ == "__main__":
    main()
