"""Run the six saved ID files with native Crucible timing, first token excluded."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

out = Path(sys.argv[1])
mode = os.environ["MODE"]
models = Path(os.environ["MODELS"])
binary = Path(os.getenv("CRUCIBLE_BIN", ".cache/crucible-v0.44.19")) / "crucible-qwen4"
model = Path(
    os.getenv("CRUCIBLE_MODEL", models / "heni86/Qwen4-35B-A3B-exl3-4.0bpw-hq-mtp1207")
)
jobs = out / "jobs.jsonl"
names = ("code_128k", "code_32k", "code_4k", "prose_128k", "prose_32k", "prose_4k")
with jobs.open("x") as f:
    for name in names:
        args = [
            "--ids-file",
            str(Path("data/speed", name + ".ids").resolve()),
            "--ctx",
            "262144",
            "--prefill",
            "4096",
            "--n",
            "128",
            "--temperature",
            "0",
            "--presence-penalty",
            "0",
            "--spec",
            "0" if mode == "ar" else "7",
            "--lookup",
            "0",
        ]
        if mode == "dflash2":
            args += [
                "--draft-head",
                "full",
                "--dflash",
                str(models / "RadixArk/Qwen4-35B-A3B-Dflash2"),
            ]
        elif mode == "mtp" and os.getenv("FULL_HEAD") == "1":
            args += ["--draft-head", "full"]
        print(
            json.dumps(
                dict(
                    args=args,
                    stdout=str(out / (name + ".out")),
                    stderr=str(out / (name + ".err")),
                )
            ),
            file=f,
        )
with (out / "server.log").open("w") as log:
    subprocess.run(
        [binary, "gen", model, "--jobs", jobs],
        env=dict(os.environ, CRUCIBLE_PLE_HOST="1"),
        stdout=log,
        stderr=subprocess.STDOUT,
        check=True,
    )
results = []
with (out / "speed.jsonl").open("x") as log:
    for name in names:
        text = (out / (name + ".out")).read_text()
        match = re.search(
            r"prefill (\d+) tok in .*?\(([\d.]+) tok/s\), decode (\d+) tok in .*?\(([\d.]+) tok/s\)",
            text,
        )
        if not match:
            raise ValueError(f"{name}: no native timing")
        n, pp, generated, decode = match.groups()
        record = dict(
            case=name,
            input_tokens=int(n),
            output_tokens=int(generated) + 1,
            prefill_tps=float(pp),
            decode_tps=float(decode),
        )
        results.append(record)
        print(json.dumps(record), file=log)
(out / "summary.json").write_text(json.dumps(results, indent=2) + "\n")
