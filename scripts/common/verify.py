"""Validate all checked-in inputs and calculate a BF16 repeat score without a GPU."""

import hashlib
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

from benchmark import ROOT, VERSIONS, rows
from tokenizers import Tokenizer

os.chdir(ROOT)
for line in Path("data/SHA256SUMS").read_text().splitlines():
    digest, filename = line.split(maxsplit=1)
    if hashlib.sha256(Path(filename).read_bytes()).hexdigest() != digest:
        sys.exit(f"checksum failed: {filename}")
corpus = rows(Path("data/quality.jsonl"))
tokenizer = Tokenizer.from_file("data/tokenizer.json")
if len(corpus) != 1180 or any(
    tokenizer.encode(r["prompt"], add_special_tokens=False).ids != r["ids"]
    for r in corpus
):
    sys.exit("quality prefix mismatch")
plan = shlex.split(
    subprocess.check_output(["scripts/libstrix/start.sh", "--plan", "speed"], text=True)
)
context = int(
    next(arg.split("=")[1] for arg in plan if arg.startswith("--max-model-len="))
)
for txt in Path("data/speed").glob("*.txt"):
    ids = list(
        map(int, txt.with_suffix(".ids").read_text().strip().strip(",").split(","))
    )
    if len(ids) + 128 > context:
        sys.exit(f"libstrix speed context too small for {txt}")
    if tokenizer.encode(txt.read_text(), add_special_tokens=False).ids != ids:
        sys.exit(f"speed token mismatch: {txt}")
for engine in VERSIONS:
    subprocess.run(
        [f"scripts/{engine}/benchmark.sh", "--plan"],
        check=True,
        stdout=subprocess.DEVNULL,
    )
out = ROOT / "results/verify"
out.mkdir(exist_ok=True)
score_file = out / "scores.json"
subprocess.run(
    [
        sys.executable,
        "scripts/common/score_kld.py",
        "--student",
        "repeat=data/bf16/kld-bf16-noisefloor-raw.jsonl",
        "--json-out",
        score_file,
    ],
    check=True,
    stdout=subprocess.DEVNULL,
)
ref = json.loads(score_file.read_text())["symmetric_topk"][0]
if ref["positions"] != 1179 or round(ref["mean"], 4) != 0.0397:
    sys.exit("unexpected reference score")
print(
    f"Checksums, 1,180 prefixes, speed fixtures, {len(VERSIONS)} active launch plans and BF16 repeat passed."
)
subprocess.run([sys.executable, "scripts/reference/verify.py"], check=True)
