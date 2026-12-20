"""Use the resident libosmos target with independent full-window sequences."""

import os
import subprocess
from pathlib import Path

from common.benchmark import write
from fixtures import sha


def dump(work, docs):
    worker = Path(os.getenv("OSMOS_SRC", ".cache/libosmos-0343")) / "bin/kld_resident"
    pack = Path(os.environ["OSMOS_PACK"])
    args = [
        worker,
        pack / "Qwen4-35B-A3B-FP8.gguf",
        pack / "Qwen4-35B-A3B-engram-BF16.gguf_file",
        str(max(len(d["ids"]) for d in docs)),
        work,
        "--full",
    ]
    write(work / "capture.json", {"worker": sha(worker), "capacity": int(args[3])})
    with (work / "ids.txt").open("x+") as stream, (work / "tool.log").open("x") as log:
        for doc in docs:
            ids = doc["ids"]
            write(work / f"window-{doc['w']}.ids.json", ids)
            print(len(ids), *ids, file=stream)
        stream.seek(0)
        subprocess.run(
            args, stdin=stream, stdout=log, stderr=subprocess.STDOUT, check=True
        )
