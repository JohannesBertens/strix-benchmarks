"""Run one pinned December release through the shared benchmark driver."""

import argparse
import hashlib
import json
import os
import subprocess as sp
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache/screen"
PINS = json.loads(Path(__file__).with_name("releases.json").read_text())
IMAGE = "ghcr.io/peonist-ai/halogen-flash-server"
DRAFT = "qwen4-35b-a3b-dflash2-mixed.hgn"


def download(url, dest, digest):
    def matches(path):
        with path.open("rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest() == digest

    if dest.exists() and matches(dest):
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        path = Path(tmp) / dest.name
        sp.run(["curl", "-fsSL", "--retry", "3", url, "-o", path], check=True)
        if not matches(path):
            raise ValueError(f"SHA256 mismatch for {dest.name}")
        path.replace(dest)


def prepare(engine, version, mode, plan):
    digest = PINS[engine][version]
    env = dict(os.environ, VERSION=version, MODE="mtp" if mode == "mixed" else mode)
    for key in ("HALOGEN_DF2_FILE", "FULL_HEAD", "WAVE_PROFILE", "TEST_RUN"):
        env.pop(key, None)
    if engine == "crucible":
        directory = CACHE / f"crucible-v{version}"
        env["CRUCIBLE_BIN"] = str(directory)
        if not plan:
            archive = directory / f"crucible-v{version}-linux-x86_64-gfx1151.tar.gz"
            download(
                f"https://github.com/jaedync/crucible-strix-halo/releases/download/v{version}/{archive.name}",
                archive,
                digest.removeprefix("sha256:"),
            )
            (directory / "lib").mkdir(exist_ok=True)
            sp.run(
                [
                    "tar",
                    "xzf",
                    archive,
                    "crucible",
                    "libcrucible_qwen4.so",
                    "manifest.json",
                ],
                cwd=directory,
                check=True,
            )
            (directory / "libcrucible_qwen4.so").replace(
                directory / "lib/libcrucible_qwen4.so"
            )
    else:
        env["HALOGEN_IMAGE"] = f"{IMAGE}@{digest}"
        if (
            not plan
            and sp.run(
                ["podman", "image", "exists", env["HALOGEN_IMAGE"]], check=False
            ).returncode
        ):
            sp.run(["podman", "pull", env["HALOGEN_IMAGE"]], check=True)
        if mode == "mixed":
            draft = CACHE / DRAFT
            if not plan:
                download(
                    f"https://huggingface.co/peonist-ai/halogen-qwen4-35b-a3b-ht4/resolve/main/{DRAFT}",
                    draft,
                    "a5d6a3d54275f58c314b6232bac245b8fcc282ffb964c39fa81c9a8010ed8c2a",
                )
            env["HALOGEN_DF2_FILE"] = str(draft)
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=PINS)
    parser.add_argument("version")
    parser.add_argument("mode", choices=["ar", "mtp", "mixed", "dflash2"])
    parser.add_argument("--waves", action="store_true", help="run short C2/C4/C8 waves")
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    if args.version not in PINS[args.engine]:
        parser.error("version missing from releases.json")
    if args.mode == "mixed" and (args.engine != "halogen" or args.version == "0.23.5"):
        parser.error("mixed requires Halogen 0.23.6 or later")
    if args.mode == "dflash2" and args.engine != "crucible":
        parser.error("dflash2 requires Crucible")
    env = prepare(args.engine, args.version, args.mode, args.plan)
    cmd = [f"scripts/{args.engine}/benchmark.sh"]
    if args.waves:
        env.update(WAVE_MAX="8", SLOTS="8")
        cmd.append("waves")
    else:
        cmd.extend(["speed", "--short"])
    if args.plan:
        cmd.append("--plan")
    raise SystemExit(sp.call(cmd, cwd=ROOT, env=env))


if __name__ == "__main__":
    main()
