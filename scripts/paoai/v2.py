"""Use the published PaoAI headers with the pinned image's 35B library."""

import os
import subprocess
from pathlib import Path

from common.benchmark import write
from fixtures import sha


def dump(work, docs):
    helper = Path(".cache/paoai-2.3.0/capture").resolve()
    if not helper.is_file():
        raise ValueError("run scripts/paoai/build-v2.sh first")
    image = Path("scripts/paoai/image.txt").read_text().strip()
    if os.getenv("PAOAI_IMAGE", image) != image:
        raise ValueError("PaoAI v2 requires the pinned 2.3.0 image")
    model = f"Qwen4-35B-A3B-STRIX-{os.environ['QUANT'].upper()}-1.0.gguf"
    ple = "Qwen4-35B-A3B-PaoAI-PLE-Q8_0.gguf"
    folder = (
        Path(os.environ["MODELS"]).resolve() / "PaoAI/Qwen4-35B-A3B-PaoAI-STRIX-GGUF"
    )
    write(
        work / "capture.json",
        {
            "model": model,
            "ple": ple,
            "image": image,
            "binary": sha(helper),
            "kv": "f16",
        },
    )
    with (work / "ids.txt").open("x+") as stream, (work / "tool.log").open("x") as log:
        for doc in docs:
            ids = doc["ids"]
            write(work / f"window-{doc['w']}.ids.json", ids)
            print(doc["w"], len(ids) - 1, *ids[:-1], file=stream)
        stream.seek(0)
        subprocess.run(
            [
                "podman",
                "run",
                "--rm",
                "-i",
                "--network",
                "none",
                "--cgroups=disabled",
                "--security-opt",
                "label=disable",
                "--device",
                "/dev/kfd",
                "--device",
                "/dev/dri",
                "--group-add",
                "keep-groups",
                "--ulimit",
                "memlock=-1",
                "-v",
                f"{folder}:/models:ro",
                "-v",
                f"{work.resolve()}:/work",
                "-v",
                f"{helper}:/capture:ro",
                "--entrypoint",
                "bash",
                image,
                "-c",
                'source /opt/paoai/profiles.sh; exec env "${ENGINE_35B_GPU_ENV[@]}" /capture "$@"',
                "capture",
                f"/models/{model}",
                f"/models/{ple}",
            ],
            stdin=stream,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
