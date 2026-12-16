"""Audit an FP8 repack against Qwen and make a separate PLE-only control."""

import argparse
import hashlib
import json
import struct
import subprocess
from pathlib import Path

from fixtures import sha


def locations(root):
    index = json.loads((root / "model.safetensors.index.json").read_text())[
        "weight_map"
    ]
    lookup = {}
    for name in sorted(set(index.values())):
        path = root / name
        with path.open("rb") as f:
            (size,) = struct.unpack("<Q", f.read(8))
            header = json.loads(f.read(size))
        header.pop("__metadata__", None)
        for key, info in header.items():
            if index[key] != name:
                raise ValueError(f"wrong shard for {key}")
            lo, hi = info["data_offsets"]
            lookup[key] = (path, 8 + size + lo, hi - lo, info["dtype"], info["shape"])
    if index.keys() != lookup.keys():
        raise ValueError("incomplete tensor index")
    return lookup


def read(loc):
    path, offset, size, *_ = loc
    with path.open("rb") as f:
        f.seek(offset)
        data = f.read(size)
        if len(data) != size:
            raise ValueError("short tensor")
        return data


def make(original, served, out):
    pin = json.loads(Path(__file__).with_name("fp8-checkpoint.json").read_text())
    for name, digest in pin["files"].items():
        if sha(original / name) != digest:
            raise ValueError(name)
    src, old = locations(original), locations(served)
    if src.keys() != old.keys():
        raise ValueError("checkpoint keys differ")
    changes = {}
    mtp = 0
    for key in sorted(src):
        a, b = src[key], old[key]
        if a[2:] != b[2:]:
            raise ValueError(key)
        if a[0].samefile(b[0]) and a[1] == b[1]:
            continue
        x, y = read(a), read(b)
        if x == y:
            continue
        if key.startswith("mtp."):
            mtp += 1
            continue
        if ".ngram_embedding.shard_" not in key:
            raise ValueError(f"unexpected non-PLE mismatch {key}")
        changes[key] = {
            "original": hashlib.sha256(x).hexdigest(),
            "served": hashlib.sha256(y).hexdigest(),
            "served_zero_bytes": y.count(0),
            "original_zero_bytes": x.count(0),
        }
    if not changes:
        raise ValueError("no PLE differences")
    out.mkdir()
    subprocess.run(
        ["cp", "-RL", "--reflink=auto", str(served) + "/.", str(out)], check=True
    )
    target = locations(out)
    for key in changes:
        path, offset, *_ = target[key]
        if path.samefile(old[key][0]):
            raise ValueError("shared output")
        with path.open("r+b") as f:
            f.seek(offset)
            f.write(read(src[key]))
        if read(target[key]) != read(src[key]):
            raise ValueError("verification failed")
    files = sorted({old[k][0].name for k in changes})
    return {
        "revision": pin["revision"],
        "tensors": len(src),
        "unchanged_mtp_differences": mtp,
        "restored": changes,
        "files": {
            n: {"served": sha(served / n), "control": sha(out / n)} for n in files
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("original", "served", "out"):
        p.add_argument(name, type=Path)
    print(json.dumps(make(**vars(p.parse_args())), indent=2))
