"""Validate all checked-in inputs and calculate a BF16 repeat score without a GPU."""

import hashlib
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark import ROOT, V2_ENGINES, VERSIONS, rows
from long_waves import hashes, prompts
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
for long_text, control in zip(prompts(), prompts("control"), strict=True):
    if not long_text.endswith(control):
        sys.exit("wave control does not end at the same source position")
for workload in ("32k", "control"):
    if len(set(hashes(workload).values())) != 24:
        sys.exit(f"invalid wave prompts for {workload}")
env = {
    k: v
    for k, v in os.environ.items()
    if k not in ("KLD_VERSION", "KV", "VERSION", "QUANT", "MODE", "WAVE_MAX", "WAVE_PROFILE")
}
with TemporaryDirectory() as work:
    for profile in ("loom-q8", "loom-q4"):
        source = Path(work) / profile
        source.mkdir()
        for asset in ("program", "parameter", "tokenizer.json"):
            (source / asset).touch()
        card = {
            "presets": {
                "chat-1m": {
                    "execution": {
                        "rows": 4,
                        "prefix_cache_capacity": 16,
                        "session_cache_capacity": 2,
                    }
                }
            }
        }
        original = json.dumps(card)
        (source / "model.json").write_text(original)
        target = source / "run-1/package"
        subprocess.run(
            [sys.executable, "scripts/nemochonk/prepare.py", source, target], check=True
        )
        card["presets"]["chat-1m"]["execution"].update(
            prefix_cache_capacity=0, session_cache_capacity=0
        )
        if (
            json.loads((target / "model.json").read_text()) != card
            or (source / "model.json").read_text() != original
        ):
            sys.exit(f"{profile}: incorrect temporary Loom card")
        plan = subprocess.check_output(
            ["scripts/loom/benchmark.sh", "speed", "--nemo", profile, "--plan"],
            env=env,
            text=True,
        )
        if "/package/model.json" not in plan or "3 independent launches" not in plan:
            sys.exit(f"{profile}: expected fresh Loom speed packages")
for name in ("masterclass", "crown"):
    profile = f"ciru-{name}"
    plan = subprocess.check_output(
        ["scripts/loom/benchmark.sh", "speed", "--nemo", profile, "--plan"],
        env=env,
        text=True,
    )
    kl_plan = subprocess.check_output(
        ["scripts/loom/benchmark.sh", "kld", "--nemo", profile, "--plan"],
        env=env,
        text=True,
    )
    if "nano-native-v2" not in kl_plan or "10240 positions" not in kl_plan:
        sys.exit(f"{profile}: incorrect KLD protocol")
    for part in (
        "3 independent launches",
        ".cache/loom-ciru5/bin/loom-serve",
        f"--preset={name}-dsa-mtp2-1m-c8",
        "prefix_cache_capacity=0",
        "session_cache_capacity=0",
    ):
        if part not in plan:
            sys.exit(f"{profile}: missing {part}")
for phase in ("speed", "waves", "tasks"):
    plan = subprocess.check_output(
        ["scripts/fastasfuck/benchmark.sh", phase, "--nemo", "faf", "--plan"],
        env=env, text=True,
    )
    if ("--chunk 8191" in plan) != (phase == "speed"):
        sys.exit(f"unexpected FAF Nano chunk setting for {phase}")
for engine, marker in {
    "gufo": "--mtp-model",
    "crucible": "--conversation-cache-mib 0",
    "libosmos": "osmos-api",
}.items():
    for phase in ("speed", "tasks", "waves"):
        plan = subprocess.check_output(
            [f"scripts/{engine}/benchmark.sh", phase, "--nemo", engine, "--plan"],
            env=env, text=True,
        )
        if marker not in plan or "mistralai/NemoChonk-Nano-95B-A7B-Preview" not in plan:
            sys.exit(f"unexpected {engine} Nano launch for {phase}")
for engine in VERSIONS:
    plan = subprocess.check_output(
        [f"scripts/{engine}/benchmark.sh", "--plan"], env=env, text=True
    )
    protocol = "v2" if engine in V2_ENGINES else "v1"
    if f"{engine} KLD {protocol}" not in plan:
        sys.exit(f"wrong KLD protocol for {engine}")
    if engine == "libstrix" and plan.count("--kv-cache-dtype=auto") != 3:
        sys.exit("expected model dtype KV across libstrix phases")
for mode in ("ar", "mtp"):
    plan = subprocess.check_output(
        ["scripts/fastasfuck/start.sh", "--plan", "speed"],
        env=dict(env, MODE=mode),
        text=True,
    )
    args = shlex.split(plan)
    overrides = {"--draft-head-2stage", "--lm-head-2stage", "--suffix-draft"}
    if overrides.intersection(arg.split("=")[0] for arg in args):
        sys.exit(
            "FastAsFuck must inherit accelerator settings from its config and image"
        )
    if args[args.index("--mtp") + 1] != ("on" if mode == "mtp" else "off"):
        sys.exit(f"incorrect FastAsFuck MTP setting for {mode}")
for phase in ("speed", "kld"):
    args = shlex.split(
        subprocess.check_output(
            ["scripts/superroc/start.sh", "--plan", phase],
            env=dict(env, MODE="auto"),
            text=True,
        )
    )
    for flag, value in (
        ("--recipe", "auto"),
        ("--sessions", "1"),
        ("--context", "262144"),
    ):
        if args[args.index(flag) + 1] != value:
            sys.exit(f"unexpected Super Roc {flag} for {phase}")
    if "--speculative" in args or "--draft-tokens" in args:
        sys.exit("Super Roc auto must inherit the recipe's drafting policy")
for engine in ("llama.cpp", "strix-llama", "hon6", "gfx1151", "snailgufo"):
    plan = subprocess.check_output(
        [f"scripts/{engine}/benchmark.sh", "speed", "--plan"],
        env=dict(env, MODE="dflash2"),
        text=True,
    )
    strategy = (
        "--speculative dflash2"
        if engine == "snailgufo"
        else "--spec-type draft-dflash2"
    )
    if strategy not in plan or "Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf" not in plan:
        sys.exit(f"missing DFlash2 strategy or model for {engine}")
for kv in ("fp8", "auto"):
    plan = subprocess.check_output(
        ["scripts/libstrix/benchmark.sh", "needle", "--plan"],
        env=dict(env, KV=kv),
        text=True,
    )
    args = shlex.split(plan)
    required = {
        f"--kv-cache-dtype={kv}",
        "--max-model-len=1048576",
        "--max-num-batched-tokens=4096",
        "--max-num-seqs=1",
        "--enforce-eager",
        f"--kv-cache-memory-bytes={(12 if kv == 'fp8' else 22) * 1024**3}",
    }
    if not required.issubset(args) or ("STRIX_QSA_MIN_ROWS=4097" in args) != (
        kv == "fp8"
    ):
        sys.exit(f"unexpected libstrix retrieval profile for {kv}")
for engine, version, ok in [
    ("gufo", "v1", True),
    ("fastasfuck", "v2", False),
    ("libstrix", "invalid", False),
]:
    result = subprocess.run(
        [f"scripts/{engine}/benchmark.sh", "kld", "--plan"],
        env=dict(env, KLD_VERSION=version),
        check=False,
        capture_output=True,
        text=True,
    )
    if (result.returncode == 0) != ok or (ok and "KLD v1" not in result.stdout):
        sys.exit(f"unexpected {engine} protocol override {version}")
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
