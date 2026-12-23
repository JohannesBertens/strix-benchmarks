"""Run one Muse-Glimmer 1.5 phase with the shared server lifecycle."""

import argparse
import datetime
import fcntl
import hashlib
import os
import subprocess as sp
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import benchmark as b
from muse import MODEL, REPO, REV, SOURCES

ROOT = (
    Path(os.environ.get("MODELS", Path.home() / "models")).resolve()
    / "muse-glimmer-1.5"
)
TARGET = ROOT / "loom/parameter/Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf"
HASH = "638bff03d01a73b9a6efb869f8044e629f42664e947d1fc41956cdc192d584fa"


def weights(engine):
    if engine == "libosmos":
        return (
            ROOT / "osmos/muse-glimmer-1.5/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf",
            "ded20b3bb3e98b9872a53e6e4c59b4b2e4c77d793c9559ac5c534d415addeb91",
            "meta-models/Muse-Glimmer-1.5-30B-GGUF",
            "916bf4e6737f6e99751310a7d4c569f21da516aa",
            "INT4-Q4_K",
        )
    return TARGET, HASH, REPO, REV, "UD-Q4_K_XL"


def draft(engine):
    if engine == "libosmos":
        return (
            ROOT / "osmos/muse-glimmer-1.5/dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf",
            "f60ab6dee1087d830cea161e8b9aa0190fe4e1dd857a78caa892aa2664f461d2",
        )
    return TARGET.with_name(
        "dflash-Muse-Glimmer-1.5-30B-Q4_K_M.gguf"
    ), "06617fd223cfaaa9ced6eb06d926a63e28b91f3ddfe9601de39933203f0e4be9"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def idle():
    b.unoccupied()
    if (
        sp.run(
            ["fuser", "/dev/kfd", *Path("/dev/dri").glob("render*")], check=False
        ).returncode
        != 1
    ):
        raise RuntimeError("GPU busy")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=[*SOURCES, "loom", "libosmos"])
    parser.add_argument("phase", choices=["speed", "waves", "kld"])
    parser.add_argument("--ar", action="store_true")
    parser.add_argument("--short", action="store_true")
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    if os.getenv("NEMO_PROFILE"):
        parser.error("unset NEMO_PROFILE when running Muse")
    engine, phase = args.engine, args.phase
    if args.short and phase != "speed":
        parser.error("--short requires speed")
    target, digest, repo, rev, quant = weights(engine)
    if args.ar and engine not in SOURCES:
        parser.error("--ar is for llama.cpp builds")
    mode = "dflash2" if not args.ar and phase != "kld" else "ar"
    os.environ.update(
        MUSE_ENGINE=engine,
        MODE=mode,
        WAVE_PROFILE="short",
        WAVE_MAX="16",
        MODELS=str(ROOT.parent),
        MUSE_TARGET=str(target),
    )
    if engine in SOURCES:
        src = Path(".cache", SOURCES[engine]).resolve()
        os.environ["MUSE_SRC"] = str(src)
    if args.plan:
        print(MODEL, engine, phase, mode, rev, flush=True)
        if phase != "kld":
            b.run(b.launcher(engine), "--plan", phase)
        return
    with Path("results/.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        idle()
        stamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S.%fZ")
        dest = Path("results/muse-glimmer-1.5") / engine / stamp
        out = dest / phase
        out.mkdir(parents=True)
        print(dest, flush=True)
        meta = {
            "model": MODEL,
            "engine": engine,
            "version": b.VERSIONS[engine],
            "mode": mode,
            "repository": repo,
            "revision": rev,
            "quant": quant,
            "phases": {phase: "running"},
            "screen": args.short,
        }
        b.write(dest / "run.json", meta)
        try:
            if sha(target) != digest:
                raise ValueError("unexpected Muse GGUF")
            meta["sha256"] = digest
            if mode == "dflash2":
                file, expected = draft(engine)
                if sha(file) != expected:
                    raise ValueError("unexpected Muse draft")
                meta["draft_sha256"] = expected
            if engine in SOURCES:
                meta["commit"] = sp.check_output(
                    ["git", "-C", src, "rev-parse", "HEAD"], text=True
                ).strip()
                meta["library"] = sha(src / "build-hip/bin/libllama.so")
            elif engine == "libosmos":
                meta["commit"] = "ca882b33276eda59a88920c48b9050d5fe2d4267"
            else:
                meta["card"] = "f9c2605dc4ebf74df66d73342575b9e2718769b8"
            idle()
            with b.telemetry(dest, meta):
                if phase == "speed":
                    b.speed(
                        engine,
                        mode,
                        out,
                        False,
                        1 if args.short else b.SPEED_REPEATS,
                        args.short,
                    )
                elif phase == "waves":
                    with b.endpoint(engine, phase, out, False) as model:
                        b.waves(engine, mode, out, model)
                else:
                    b.run(
                        ".cache/kld-env/bin/python",
                        "scripts/muse/quality.py",
                        engine,
                        out.resolve(),
                    )
            meta["phases"][phase] = "complete"
        except Exception as exc:
            meta["phases"][phase] = str(exc)
            raise
        finally:
            b.write(dest / "run.json", meta)


if __name__ == "__main__":
    main()
