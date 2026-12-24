"""One serial, greedy quality evaluation. Run from the repository root."""

import argparse
import csv
import datetime
import fcntl
import hashlib
import io
import json
import os
import random
import re
import signal
import subprocess as sp
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = ROOT / ".cache/quality"
sys.path.insert(0, str(HERE.parent / "common"))
import benchmark as bench

COUNTS = {
    "ifeval": 541,
    "humaneval_plus": 164,
    "gpqa_diamond": 198,
    "math500": 500,
    "mmlu_pro": 700,
}
LIMITS = {
    "ifeval": 2048,
    "humaneval_plus": 2048,
    "gpqa_diamond": 4096,
    "math500": 4096,
    "mmlu_pro": 2048,
}
IMAGE = "localhost/strix-human:1"


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def choice(question, options):
    lines = [f"{chr(65 + i)}. {opt}" for i, opt in enumerate(options)]
    return "\n".join(
        [
            question,
            *lines,
            "Explain briefly. End with a separate line 'Answer: X' using only the correct option letter for X.",
        ]
    )


def load():
    sp.run(["sha256sum", "--quiet", "-c", HERE / "checksums"], cwd=CACHE, check=True)
    sys.path.insert(0, str(CACHE))
    os.environ["NLTK_DATA"] = str(CACHE / "nltk_data")
    import pyarrow.parquet as pq
    from instruction_following_eval import evaluation_lib as ev

    tasks = {k: [] for k in COUNTS}
    for x in ev.read_prompt_list(CACHE / "instruction_following_eval/input_data.jsonl"):
        tasks["ifeval"].append((x.key, x.prompt, x))
    for x in bench.rows(CACHE / "human.jsonl"):
        prompt = (
            "Return a single Python code block implementing this function. Include imports and the full signature.\n"
            + x["prompt"]
        )
        tasks["humaneval_plus"].append((x["task_id"], prompt, x))
    with zipfile.ZipFile(CACHE / "gpqa.zip") as z:
        # The authors publish this distribution password in their README.
        data = z.read("dataset/gpqa_diamond.csv", pwd=b"deserted-untie-orchid")
    rng = random.Random(42)
    for i, x in enumerate(csv.DictReader(io.StringIO(data.decode()))):
        opts = [x["Correct Answer"]] + [x[f"Incorrect Answer {j}"] for j in range(1, 4)]
        order = list(range(4))
        rng.shuffle(order)
        tasks["gpqa_diamond"].append(
            (
                i,
                choice(x["Question"], [opts[j] for j in order]),
                chr(65 + order.index(0)),
            )
        )
    for x in bench.rows(CACHE / "math.jsonl"):
        tasks["math500"].append(
            (
                x["unique_id"],
                x["problem"] + r" Show your work and put the final answer in \boxed{}.",
                x["answer"],
            )
        )
    rows = pq.read_table(CACHE / "mmlu.parquet").to_pylist()
    for subject in sorted({x["category"] for x in rows}):
        group = [x for x in rows if x["category"] == subject]
        for x in sorted(group, key=lambda x: digest(f"strix-v1/{x['question_id']}"))[
            :50
        ]:
            tasks["mmlu_pro"].append(
                (
                    f"{subject}/{x['question_id']}",
                    choice(x["question"], x["options"]),
                    x["answer"],
                )
            )
    for k, v in tasks.items():
        if len(v) != COUNTS[k] or len({i for i, _, _ in v}) != len(v):
            raise ValueError(f"{k} invalid inputs: {len(v)}")
    return tasks


def code_score(x, answer):
    match = re.search(
        r"```(?:python|py)?\s*\n(.*?)```", answer, re.DOTALL | re.IGNORECASE
    )
    code = match[1] if match else answer
    program = (
        code + "\n" + x["test"] + "\ncheck(" + x["entry_point"] + ")\nprint('passed')\n"
    )
    cmd = [
        "podman",
        "run",
        "--rm",
        "-i",
        "--pull=never",
        "--network=none",
        "--read-only",
        "--cap-drop=all",
        "--security-opt=no-new-privileges",
        "--pids-limit=32",
        "--memory=1g",
        "--timeout=12",
        "--ulimit=cpu=6:7",
        IMAGE,
    ]
    result = sp.run(
        cmd,
        check=False,
        input=program.encode(),
        stdout=sp.PIPE,
        stderr=sp.DEVNULL,
        timeout=45,
    )
    if result.returncode in (125, 126, 127):
        raise RuntimeError(f"Podman failed ({result.returncode})")
    return result.returncode == 0 and result.stdout.rstrip().endswith(b"passed")


def score(k, x, answer):
    if k == "ifeval":
        from instruction_following_eval import evaluation_lib as ev
        from langdetect import DetectorFactory

        DetectorFactory.seed = 0
        strict = ev.test_instruction_following_strict(x, {x.prompt: answer})
        loose = ev.test_instruction_following_loose(x, {x.prompt: answer})
        return {
            "correct": strict.follow_all_instructions,
            "strict": strict.follow_instruction_list,
            "loose": loose.follow_instruction_list,
        }
    if k == "humaneval_plus":
        return {"correct": code_score(x, answer)}
    if k == "math500":
        from math_verify import parse, verify

        gold = parse(r"\boxed{" + x + "}")
        pred = parse(answer)
        return {"correct": bool(pred and verify(gold, pred)), "invalid": not pred}
    m = re.search(
        r"(?im)^\s*(?:answer\s*:\s*)?\(?([A-J])\)?[.\s]*\Z", answer.replace("*", "")
    )
    return {"correct": bool(m and m[1].upper() == x), "invalid": not m}


def request(model, k, prompt, options):
    body = dict(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=LIMITS[k],
        stream=False,
        **options,
    )
    req = urllib.request.Request(
        bench.BASE + "/v1/chat/completions",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as response:
        return json.load(response)


def summarize(rows):
    n = len(rows)
    correct = sum(r["correct"] for r in rows)
    stats = {
        "completed": n,
        "correct": correct,
        "accuracy": correct / n,
        "truncated": sum(r["finish"] == "length" for r in rows),
        "invalid": sum(r.get("invalid", False) for r in rows),
        "seconds": sum(r["seconds"] for r in rows),
    }
    if "strict" in rows[0]:
        for key in ("strict", "loose"):
            checks = [v for r in rows for v in r[key]]
            stats[key + "_instructions"] = sum(checks) / len(checks)
            stats[key + "_prompts"] = sum(all(r[key]) for r in rows) / n
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify inputs and graders without inference",
    )
    parser.add_argument(
        "--retry",
        type=Path,
        help="failed run directory, preserve and reuse scored cases",
    )
    parser.add_argument(
        "--profile", choices=["qwen4", "nemochonk", "muse"], default="qwen4"
    )
    args = parser.parse_args()
    os.chdir(ROOT)
    random.seed(42)
    tasks = load()
    if args.check:
        x = tasks["humaneval_plus"][0][2]
        assert code_score(x, x["prompt"] + x["canonical_solution"])
        assert not code_score(x, "def has_close_elements(*args): return False")
        assert score("math500", "1/2", r"\boxed{0.5}")["correct"]
        assert score("mmlu_pro", "B", "Answer: B")["correct"]
        assert not score("gpqa_diamond", "C", "Answer: A")["correct"]
        for _, _, x in tasks["ifeval"]:
            score("ifeval", x, "Example.")
        print(COUNTS)
        return
    if any(
        os.getenv(v) for v in ("MUSE_ENGINE", "NEMO_PROFILE", "PLAN", "CRUCIBLE_MODEL")
    ):
        raise ValueError("unset conflicting launcher overrides")
    if args.profile == "nemochonk":
        engine, quant, revision = bench.NEMO_PROFILES["loom-q4"]
        mode = "mtp"
        os.environ.update(
            NEMO_PROFILE="loom-q4", MODE=mode, QUANT=quant, PRESET="chat-1m"
        )
        folder = "nemochonk/loom-q4"
        expected = bench.NEMO
        version = bench.NEMO_VERSIONS[engine]
        label = f"{expected} {quant}"
    elif args.profile == "muse":
        from muse import MODEL

        engine, mode = "libosmos", "dflash2"
        os.environ.update(MUSE_ENGINE=engine, MODE=mode)
        folder = "muse-glimmer-1.5/libosmos"
        expected = MODEL
        version = bench.VERSIONS[engine]
        label = f"{expected} INT4-Q4_K"
        revision = "916bf4e6737f6e99751310a7d4c569f21da516aa"
    else:
        engine, mode = "crucible", "dflash2"
        os.environ.update(MODE=mode, CRUCIBLE_BIN=str(ROOT / ".cache/crucible-v0.45.1"))
        folder = "crucible"
        expected = "bench"
        version = "0.45.1"
        label = "Qwen4-35B-A3B EXL3 4.0bpw"
        revision = None
    options = bench.extra(engine, mode)
    if args.profile == "muse":
        # Quality uses the lowest supported effort, independently of speed.
        options["reasoning_effort"] = "low"
    if args.profile == "qwen4":
        options["chat_template_kwargs"] = {"enable_thinking": False}
    meta = {
        "engine": engine,
        "version": version,
        "mode": mode,
        "model": label,
        "revision": revision,
        "options": options,
        "profile": args.profile,
        "phases": {"quality": "running"},
        "counts": COUNTS,
        "limits": LIMITS,
        "temperature": 0,
        "concurrency": 1,
        "script": digest(HERE.joinpath("run.py").read_text()),
        "fixtures": digest(HERE.joinpath("checksums").read_text()),
    }
    old = {}
    if args.retry:
        previous = json.loads((args.retry / "run.json").read_text())
        if previous["phases"]["quality"] != "failed" or any(
            previous[k] != meta[k]
            for k in (
                "fixtures",
                "limits",
                "counts",
                "model",
                "version",
                "mode",
                "options",
            )
        ):
            raise ValueError("incompatible failed run")
        meta["retry_of"] = args.retry.name
        for k in tasks:
            path = args.retry / "quality" / (k + ".jsonl")
            if path.exists():
                old[k] = bench.rows(path)
    with (ROOT / "results/.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        bench.unoccupied()
        busy = int(Path("/sys/class/drm/card0/device/gpu_busy_percent").read_text())
        if busy or sp.run(["fuser", "/dev/kfd"], check=False).returncode != 1:
            raise RuntimeError("GPU busy or availability unknown")
        stamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S.%fZ")
        root = Path("results") / folder / stamp
        out = root / "quality"
        work = out / "work"
        work.mkdir(parents=True)
        print(root, flush=True)
        bench.write(root / "run.json", meta)
        start = time.monotonic()
        summary = {}
        try:
            with bench.endpoint(engine, "speed", out, False) as model:
                if model != expected:
                    raise ValueError(model)
                for k, items in tasks.items():
                    rows = []
                    with (out / (k + ".jsonl")).open("x", buffering=1) as log:
                        for index, (uid, prompt, x) in enumerate(items):
                            if index < len(old.get(k, [])):
                                row = old[k][index]
                                if row["id"] != uid or row["prompt_sha256"] != digest(
                                    prompt
                                ):
                                    raise ValueError("retry input mismatch")
                            else:
                                begin = time.monotonic()
                                response = request(model, k, prompt, options)
                                bench.write(work / f"{k}-{index}.json", response)
                                c = response["choices"][0]
                                answer = (
                                    (c["message"].get("content") or "")
                                    .split("</think>")[-1]
                                    .strip()
                                )
                                if not answer and c["finish_reason"] != "length":
                                    raise ValueError(f"empty response {k} {uid}")
                                row = dict(
                                    id=uid,
                                    prompt_sha256=digest(prompt),
                                    finish=c["finish_reason"],
                                    usage=response.get("usage"),
                                    **score(k, x, answer),
                                )
                                row["seconds"] = time.monotonic() - begin
                            log.write(json.dumps(row) + "\n")
                            rows.append(row)
                            if (
                                len(rows) % 25 == 0
                                or len(rows) == len(items)
                                or len(rows) == 1
                            ):
                                summary[k] = summarize(rows)
                                bench.write(out / "summary.json", summary)
                                print(k, len(rows), summary[k]["correct"], flush=True)
            meta["phases"]["quality"] = "complete"
        except BaseException as e:
            meta["phases"]["quality"] = "failed"
            meta["error"] = type(e).__name__
            raise
        finally:
            meta["elapsed_seconds"] = time.monotonic() - start
            bench.write(root / "run.json", meta)
    return root


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    main()
