"""Compile the native collector against the configured server build."""

import os
import shlex
import subprocess
from pathlib import Path

from common.benchmark import write
from fixtures import sha


def build(server, dest, engine):
    lib = server.parent
    src = (
        Path(os.getenv("LLAMA_SRC", lib.parents[1]))
        if engine == "llama.cpp"
        else lib.parents[1]
    )
    subprocess.run(
        [
            "c++",
            "-std=c++17",
            "-O2",
            f"-I{src}/include",
            f"-I{src}/ggml/include",
            "scripts/llama.cpp/v2.cpp",
            f"-L{lib}",
            f"-Wl,-rpath,{lib}",
            "-lllama",
            "-o",
            dest,
        ],
        check=True,
    )


def dump(work, docs, engine="llama.cpp"):
    plan = shlex.split(
        subprocess.check_output(
            [f"scripts/{engine}/start.sh", "--plan", "kld"], text=True
        )
    )
    server = Path(plan[0]).resolve(strict=True)
    model = plan[plan.index("-m") + 1]
    helper = work / "capture"
    build(server, helper, engine)
    write(
        work / "capture.json",
        {
            "model": Path(model).name,
            "library": sha(server.parent / "libllama.so"),
            "binary": sha(helper),
        },
    )
    with (work / "ids.txt").open("x+") as stream, (work / "tool.log").open("x") as log:
        for doc in docs:
            ids = doc["ids"]
            write(work / f"window-{doc['w']}.ids.json", ids)
            print(doc["w"], len(ids) - 1, *ids[:-1], file=stream)
        stream.seek(0)
        subprocess.run(
            [helper, model, work],
            stdin=stream,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
