"""One native Gufo AR prefill per window, preserving uncompressed logits."""

import os
import struct
import subprocess
from pathlib import Path

from common.benchmark import write
from fixtures import sha


def dump(work, docs):
    probe = Path(".cache/snailgufo/probe").resolve()
    if not probe.is_file():
        raise ValueError("run scripts/snailgufo/build.sh first")
    with (work / "inputs.bin").open("xb") as f:
        for doc in docs:
            ids = doc["ids"]
            write(work / f"window-{doc['w']}.ids.json", ids)
            f.write(struct.pack(f"<{len(ids)}i", len(ids) - 1, *ids[:-1]))
    model = subprocess.check_output(
        [
            "bash",
            "-c",
            'source scripts/common/env.sh; weights; printf "%s" "$file"',
            "scripts/snailgufo/start.sh",
        ],
        text=True,
    )
    image = os.getenv("GUFO_BUILD_IMAGE", "localhost/mbufo-build:1213")
    args = [
        "--model",
        "/models/" + model,
        "--batch",
        "2048",
        "--context",
        "4096",
        "--prompt",
        "benchmark-v2",
        "--logit-rows",
        "2048",
    ]
    write(
        work / "capture.json",
        {
            "probe": sha(probe),
            "image": image,
            "args": args,
            "mode": "ar",
            "inputs": sha(work / "inputs.bin"),
        },
    )
    with (work / "tool.log").open("w") as log:
        subprocess.run(
            [
                "podman",
                "run",
                "--rm",
                "--network",
                "none",
                "--security-opt",
                "label=disable",
                "--group-add",
                "keep-groups",
                "--device",
                "/dev/kfd",
                "--device",
                "/dev/dri",
                "-v",
                f"{os.environ['MODELS']}:/models:ro",
                "-v",
                f"{work}:/work",
                "-v",
                f"{probe}:/probe:ro",
                "--entrypoint",
                "/probe",
                image,
                *args,
            ],
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
