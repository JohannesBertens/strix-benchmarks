"""Install only the selected runtime and text pack on local SSD."""

import argparse
import hashlib
import subprocess as sp
import sys
import tarfile
from pathlib import Path

from profiles import PROFILES, ROOT

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flash"))
from download import fetch


def runtime(profile):
    p = PROFILES[profile]
    if profile == "crucible":
        dest = Path(".cache/crucible-v" + p["version"])
        (dest / "lib").mkdir(parents=True, exist_ok=True)
        archive = dest / "runtime.tar.gz"
        if not archive.exists():
            sp.run(
                [
                    "curl",
                    "-fsSL",
                    "--retry",
                    "4",
                    "https://github.com/jaedync/crucible-strix-halo/releases/download/v0.58.2/crucible-v0.58.2-linux-x86_64-gfx1151.tar.gz",
                    "-o",
                    archive,
                ],
                check=True,
            )
        with archive.open("rb") as f:
            if "sha256:" + hashlib.file_digest(f, "sha256").hexdigest() != p["digest"]:
                raise ValueError("Unexpected release")
        with tarfile.open(archive) as tar:
            for name in ("crucible", "manifest.json", "libcrucible_flashnext.so"):
                tar.extract(
                    name, dest / "lib" if name.endswith(".so") else dest, filter="data"
                )
    else:
        image = (
            "gufo-org/toolboxes/gufo-runtime"
            if profile == "gufo"
            else "peonist-ai/halogen-flash-server"
        )
        sp.run(["podman", "pull", f"ghcr.io/{image}@{p['digest']}"], check=True)


def include(profile, path):
    if profile == "crucible":
        return True
    if profile == "halogen":
        return path.startswith("tokenizer/") or path in {
            "qwen38-flash-next-ht43.hgn",
            "qwen38-flash-next-ngram.hgn",
            "qwen38-flash-next-drafter-r2-ht4.hgn",
            "README.md",
            "LICENSE",
        }
    return (
        path.startswith("UD-Q4_K_XL/")
        or path == "Qwen3.8-Flash-Next-DFlash2-Q4_K_M.gguf"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("--runtime-only", action="store_true")
    args = parser.parse_args()
    runtime(args.profile)
    if not args.runtime_only:
        for name, revision in PROFILES[args.profile]["sources"].items():
            fetch(
                name,
                revision,
                ROOT / args.profile,
                {},
                lambda path: include(args.profile, path),
            )
