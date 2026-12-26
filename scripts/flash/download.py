"""Fetch the two pinned Flash trees, sharing identical immutable weights."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from urllib.parse import quote

REVISIONS = {
    "masterclass": "081809e855bba5e539ce3500359c3c168c9f922e",
    "crown": "c088aac60233e0d3760c7696c4a5a92414811cbb",
}
ROOT = Path(os.environ.get("MODELS", Path.home() / "models")) / "mistral-5-flash"
WHEEL = "01ab758a8f9e39e75f27671274b4e3176e28f4e18eb3a23091f36a8e20861d1b"


def validate(p, item):
    if p.is_symlink() or p.stat().st_size != item["size"]:
        raise ValueError(f"Bad size or symlink {p}")
    with p.open("rb") as f:
        if "lfs" in item:
            expected = item["lfs"]["sha256"]
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        else:
            expected = item["blobId"]
            digest = hashlib.sha1(
                f"blob {item['size']}\0".encode() + f.read()
            ).hexdigest()
    if digest != expected or (item["rfilename"].endswith(".whl") and digest != WHEEL):
        raise ValueError(f"Hash mismatch {p}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--metadata",
        action="store_true",
        help="Fetch supporting files without parameter tensors",
    )
    args = parser.parse_args()
    seen = {}
    for variant, revision in REVISIONS.items():
        name = "ciruai/Mistral-5-Flash-422B-A24B-Ciru-" + variant.upper()
        fetch(
            name,
            revision,
            ROOT / variant,
            seen,
            lambda path: not args.metadata or not path.startswith("parameter/"),
        )


def fetch(name, revision, root, seen, include):
    root.mkdir(parents=True, exist_ok=True)
    curl = [
        "curl",
        "--fail",
        "--silent",
        "--show-error",
        "--location",
        "--retry",
        "5",
        "--connect-timeout",
        "30",
        "--speed-limit",
        "1024",
        "--speed-time",
        "120",
    ]
    repo = json.loads(
        subprocess.check_output(
            [
                *curl,
                f"https://huggingface.co/api/models/{name}/revision/{revision}?blobs=true",
            ]
        )
    )
    if repo["sha"] != revision:
        raise ValueError(name)
    for item in repo["siblings"]:
        path = item["rfilename"]
        if Path(path).is_absolute() or ".." in Path(path).parts:
            raise ValueError(path)
        if not include(path):
            continue
        dst = root / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        key = item.get("lfs", {}).get("sha256")
        if key in seen and not dst.exists():
            os.link(seen[key], dst)
            continue
        if dst.exists():
            if key not in seen or not dst.samefile(seen[key]):
                validate(dst, item)
        else:
            part = dst.with_suffix(dst.suffix + ".part")
            size = part.stat().st_size if part.exists() else 0
            if shutil.disk_usage(root).free < item["size"] - size + 5 * 1024**3:
                raise OSError("Insufficient SSD space")
            print(name, path, item["size"], flush=True)
            if size != item["size"] or not part.exists():
                subprocess.run(
                    [
                        *curl,
                        "-C",
                        "-",
                        "-o",
                        part,
                        f"https://huggingface.co/{name}/resolve/{revision}/{quote(path)}",
                    ],
                    check=True,
                )
            validate(part, item)
            part.rename(dst)
        if key:
            seen[key] = dst
    print("Verified", name, revision, flush=True)


if __name__ == "__main__":
    main()
