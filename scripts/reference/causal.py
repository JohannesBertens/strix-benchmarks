"""Feed exact token IDs to native AR readers in independent windows."""

import json
import os
import subprocess
from pathlib import Path

from common.benchmark import write
from fixtures import sha


def run_reader(engine, work, docs):
    work = work.resolve()
    with (work / "windows.txt").open("x") as stream:
        for doc in docs:
            write(work / f"window-{doc['w']}.ids.json", doc["ids"])
            print(doc["w"], *doc["ids"], file=stream)
    plan = [f"scripts/{engine}/start.sh", "kld"]
    env = dict(os.environ, MODE="ar", BENCH_ROWS=str(work))
    write(
        work / "capture.json",
        {
            "launcher": sha(Path(plan[0])),
            "mode": "ar",
            "inputs": sha(work / "windows.txt"),
        },
    )
    with (work / "tool.log").open("x") as log:
        subprocess.run(plan, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
