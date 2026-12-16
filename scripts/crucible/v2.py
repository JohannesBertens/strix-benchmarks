"""Use Crucible's greedy gen jobs to dump each exact prefix's next-token logits."""

import json
import os
import subprocess
from pathlib import Path


def dump(work, docs):
    binary = (
        Path(os.getenv("CRUCIBLE_BIN", ".cache/crucible-v0.44.33")) / "crucible-qwen4"
    )
    model = os.getenv(
        "CRUCIBLE_MODEL",
        Path(os.environ["MODELS"]) / "heni86/Qwen4-35B-A3B-exl3-4.0bpw-hq-mtp1207",
    )
    rows = work / "rows"
    rows.mkdir()
    index = 0
    for doc in docs:
        # The pinned CLI accepts at most 256 jobs per model load.
        for start in range(0, len(doc["positions"]), 256):
            jobs = work / f"jobs-{index}.jsonl"
            with jobs.open("x") as stream:
                for pos in doc["positions"][start : start + 256]:
                    ids = ",".join(map(str, doc["ids"][:pos]))
                    args = [
                        "--ids",
                        ids,
                        "--ctx",
                        "5000",
                        "--prefill",
                        "4096",
                        "--n",
                        "1",
                        "--spec",
                        "0",
                        "--dump-logits",
                        str(rows / f"{index}.bin"),
                    ]
                    print(
                        json.dumps(
                            {
                                "args": args,
                                "stdout": str(rows / f"{index}.out"),
                                "stderr": str(rows / f"{index}.err"),
                            }
                        ),
                        file=stream,
                    )
                    index += 1
            with jobs.with_suffix(".log").open("x") as log:
                subprocess.run(
                    [binary, "gen", model, "--jobs", jobs],
                    env=dict(os.environ, CRUCIBLE_PLE_HOST="1"),
                    check=True,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
