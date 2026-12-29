"""One greedy quality evaluation. Run from the repository root."""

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
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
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
BOUNDED = {
    "ifeval": 4096,
    "humaneval_plus": 4096,
    "gpqa_diamond": 16384,
    "math500": 8192,
    "mmlu_pro": 8192,
}
TOOL_LIMITS = {"standard": 2048, "hard": 4096, "timeout": 180, "default_turns": 8}


def tool_cap(scenario_id):
    return TOOL_LIMITS["standard" if int(scenario_id[3:]) <= 69 else "hard"]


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


EFFORT = {"qwen4": "xhigh", "nemochonk": "max", "muse": "xhigh"}
CONTEXT = {"qwen4": 262144, "nemochonk": 1048576, "muse": 262144}


def post(route, body, timeout):
    req = urllib.request.Request(
        bench.BASE + route,
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def request(model, k, prompt, options, full=None, limits=None, timeout=600):
    body = dict(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        stream=False,
        **options,
    )
    if not full:
        body["max_tokens"] = (limits or LIMITS)[k]
    elif full == "qwen4":
        tokens = post("/v1/tokenize", body, None)["tokens"]
        body["max_tokens"] = CONTEXT[full] - len(tokens) + 1
    elif full == "nemochonk":
        count = post("/v1/chat/completions/input_tokens", body, None)["input_tokens"]
        body["max_tokens"] = CONTEXT[full] - count
    # libosmos gives an omitted max_tokens all remaining context.
    return post("/v1/chat/completions", body, None if full else timeout)


def summarize(rows):
    n = len(rows)
    correct = sum(r["correct"] for r in rows)
    stats = {
        "completed": n,
        "correct": correct,
        "accuracy": correct / n,
        "truncated": sum(r["finish"] == "length" for r in rows),
        "invalid": sum(r.get("invalid", False) for r in rows),
        "seconds": sum(r["seconds"] for r in rows if r["seconds"] is not None),
    }
    if "strict" in rows[0]:
        for key in ("strict", "loose"):
            checks = [v for r in rows for v in r[key]]
            stats[key + "_instructions"] = sum(checks) / len(checks)
            stats[key + "_prompts"] = sum(all(r[key]) for r in rows) / n
    return stats


SHORT = {k: COUNTS[k] for k in ("ifeval", "humaneval_plus", "gpqa_diamond")}


BASELINE = Path("results/reference/20261223T160326Z/quality.json")


def baseline_path(profile):
    runs = json.loads(BASELINE.read_text())["runs"]
    return Path(runs[list(EFFORT).index(profile)]["source"]).parents[1]


def misses(profile, tasks):
    root = baseline_path(profile)
    meta = json.loads((root / "run.json").read_text())
    if (
        meta["phases"]["quality"] != "complete"
        or meta.get("profile", "qwen4") != profile
        or meta["fixtures"] != digest((HERE / "checksums").read_text())
        or meta["limits"] != LIMITS
    ):
        raise ValueError(f"baseline mismatch: {root}")
    result = {}
    for k, items in tasks.items():
        rows = bench.rows(root / "quality" / (k + ".jsonl"))
        result[k] = []
        for item, row in zip(items, rows, strict=True):
            if (item[0], digest(item[1])) != (row["id"], row["prompt_sha256"]):
                raise ValueError(f"baseline prompt mismatch: {k}")
            if not row["correct"] or row["finish"] == "length":
                result[k].append(item)
    return result


def origin(path, meta):
    return {
        "response": str(path.relative_to(ROOT) if path.is_absolute() else path),
        "response_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "effort": meta.get("options", {}).get("reasoning_effort", "off"),
        "limits": meta["limits"],
        "concurrency": meta["concurrency"],
    }


def reuse(paths, tasks, meta):
    saved = {k: {} for k in tasks}
    for path in paths:
        previous = json.loads((path / "run.json").read_text())
        if previous["phases"]["quality"] not in ("failed", "complete") or any(
            previous.get(k) != meta.get(k)
            for k in (
                "fixtures",
                "limits",
                "temperature",
                "profile",
                "revision",
                "engine",
                "model",
                "version",
                "mode",
                "speed_source",
                "options",
            )
        ):
            raise ValueError(f"incompatible run {path}")
        for k, items in tasks.items():
            source = path / "quality" / (k + ".jsonl")
            if not source.exists():
                continue
            expected = {uid: digest(prompt) for uid, prompt, _ in items}
            for i, row in enumerate(bench.rows(source)):
                uid = row["id"]
                if uid not in expected:
                    continue
                if row["prompt_sha256"] != expected[uid]:
                    raise ValueError(f"prompt changed for {k} {uid}")
                if "origin" not in row:
                    if previous["concurrency"] != 1 or previous.get("retry_of"):
                        raise ValueError("untraceable legacy response")
                    row["origin"] = origin(
                        path / "quality" / "work" / f"{k}-{i}.json", previous
                    )
                o = row["origin"]
                if (
                    o["effort"] != meta["options"].get("reasoning_effort", "off")
                    or o["limits"] != meta["limits"]
                    or hashlib.sha256(Path(o["response"]).read_bytes()).hexdigest()
                    != o["response_sha256"]
                ):
                    raise ValueError(f"source mismatch for {k} {uid}")
                if uid in saved[k] and saved[k][uid]["origin"] != o:
                    raise ValueError(f"conflicting answers for {k} {uid}")
                saved[k][uid] = row
    return {k: list(rows.values()) for k, rows in saved.items()}


def recover_saved(path, previous, tasks, old, meta):
    """Retry a timed-out grader on its saved response, without inventing timestamps."""
    if (
        previous.get("error") not in {"TimeoutExpired", "TimeoutError"}
        or not meta.get("selection_sha256")
        or previous.get("selection_sha256") != meta["selection_sha256"]
        or previous["concurrency"] != meta["concurrency"]
    ):
        return
    for task in tasks:
        graded = {r["id"] for r in old[task]}
        for i, (uid, prompt, x) in enumerate(tasks[task]):
            file = path / "quality/work" / f"{task}-{i}.json"
            if uid in graded or not file.exists():
                continue
            reply = json.loads(file.read_text())
            if reply["model"] != meta["model"]:
                raise ValueError("Unexpected saved response model")
            c = reply["choices"][0]
            answer = (c["message"].get("content") or "").split("</think>")[-1].strip()
            old[task].append(
                dict(
                    id=uid,
                    prompt_sha256=digest(prompt),
                    finish=c["finish_reason"],
                    usage=reply["usage"],
                    origin=origin(file, previous),
                    capture=path.name,
                    seconds=None,
                    timing_unavailable=True,
                    clients=1 if i < 3 else previous["concurrency"],
                    **score(task, x, answer),
                )
            )


def collect(model, k, items, meta, full, previous, work):
    jobs = meta["concurrency"]
    saved = {r["id"] for r in previous}
    yield from previous

    def infer(index, prompt, width):
        begin = time.monotonic()
        response = request(
            model,
            k,
            prompt,
            meta["options"],
            full,
            meta["limits"],
            meta.get("http_timeout_seconds", {}).get(k, 600),
        )
        end = time.monotonic()
        file = work / f"{k}-{index}.json"
        bench.write(file, response)
        return (
            begin,
            end,
            response["choices"][0],
            response.get("usage"),
            origin(file, meta),
            width,
        )

    remaining = [(i, item) for i, item in enumerate(items) if item[0] not in saved]
    # Three distinct single-client samples per sizeable task. Never
    # repeat a prompt for calibration. Then keep two requests in flight.
    n = 3 if jobs == 2 and len(remaining) >= 20 else 0
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for width, group in [(1, remaining[:n]), (jobs, remaining[n:])]:
            todo = iter(group)
            pending = {}

            def fill(todo=todo, pending=pending, width=width):
                while len(pending) < width:
                    job = next(todo, None)
                    if job is None:
                        return
                    index, (uid, prompt, x) = job
                    pending[pool.submit(infer, index, prompt, width)] = (uid, prompt, x)

            fill()
            while pending:
                done, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in done:
                    uid, prompt, x = pending.pop(future)
                    begin, end, c, usage, source, clients = future.result()
                    if width > 1:
                        fill()
                    answer = (
                        (c["message"].get("content") or "")
                        .split("</think>")[-1]
                        .strip()
                    )
                    if not answer and not full and c["finish_reason"] != "length":
                        raise ValueError(f"empty response {k} {uid}")
                    row = dict(
                        id=uid,
                        prompt_sha256=digest(prompt),
                        finish=c["finish_reason"],
                        usage=usage,
                        **score(k, x, answer),
                    )
                    row["seconds"] = time.monotonic() - begin
                    if full or jobs > 1 or meta["limits"] != LIMITS:
                        row.update(
                            started=begin,
                            ended=end,
                            capture=work.parents[1].name,
                            origin=source,
                            clients=clients,
                        )
                    yield row
                    fill()


def main():
    from flash_tools import CONFIGS, configure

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
        "--profile", choices=["qwen4", "nemochonk", "muse", *CONFIGS], default="qwen4"
    )
    effort = parser.add_mutually_exclusive_group()
    effort.add_argument(
        "--bounded",
        action="store_true",
        help="Low effort with the recommended per-task budgets",
    )
    effort.add_argument(
        "--retry-length",
        type=Path,
        help="Separate double-budget pass for length finishes from a bounded run",
    )
    effort.add_argument(
        "--low-unlimited",
        action="store_true",
        help="Low reasoning with all remaining context",
    )
    effort.add_argument(
        "--max-thinking",
        action="store_true",
        help="Highest effort and full available context",
    )
    parser.add_argument(
        "--short", action="store_true", help="IFEval, HumanEval+ and GPQA Diamond only"
    )
    parser.add_argument("--jobs", choices=[1, 2], type=int, default=1)
    parser.add_argument(
        "--misses",
        action="store_true",
        help="Retry incorrect or length-limited baseline responses",
    )
    parser.add_argument(
        "--reuse",
        type=Path,
        action="append",
        default=[],
        help="Reuse matching completed answers, repeatable",
    )
    parser.add_argument(
        "--plan",
        action="store_true",
        help="Validate reuse and count remaining requests without inference",
    )
    parser.add_argument(
        "--light", action="store_true", help="Fixed 250-prompt stratified Flash screen"
    )
    args = parser.parse_args()
    bounded = args.bounded or args.retry_length is not None
    flash = args.profile in CONFIGS
    if args.light and not flash:
        parser.error("--light requires a Flash configuration")
    if flash and (not args.bounded or args.short or args.misses or args.retry_length):
        parser.error("Flash requires --bounded and all five tasks")
    if flash and args.jobs > 1 and args.profile != "fitq2":
        parser.error("The tested Halogen and Loom packs each have one slot")
    if args.retry_length and (args.short or args.misses or args.check):
        parser.error("--retry-length requires an unfiltered bounded source")
    counts = SHORT if args.short else COUNTS
    os.environ["QUALITY_SLOTS"] = str(args.jobs)
    full = args.profile if args.max_thinking or args.low_unlimited else None
    os.chdir(ROOT)
    random.seed(42)
    loaded = load()
    tasks = {k: loaded[k] for k in counts}
    if args.light:
        from light_study import select, strata

        selected = select(strata(loaded, CACHE))
        tasks = {
            k: [item for item in items if item[0] in selected[k]]
            for k, items in tasks.items()
        }
        counts = {k: len(v) for k, v in tasks.items()}
        if (
            counts != {k: len(v) for k, v in selected.items()}
            or sum(counts.values()) != 250
        ):
            raise ValueError("Unexpected light prompt selection")
    if args.misses:
        tasks = misses(args.profile, tasks)
        counts = {k: len(v) for k, v in tasks.items()}
    if args.check:
        x = loaded["humaneval_plus"][0][2]
        assert code_score(x, x["prompt"] + x["canonical_solution"])
        assert not code_score(x, "def has_close_elements(*args): return False")
        assert score("math500", "1/2", r"\boxed{0.5}")["correct"]
        assert score("mmlu_pro", "B", "Answer: B")["correct"]
        assert not score("gpqa_diamond", "C", "Answer: A")["correct"]
        for _, _, x in tasks["ifeval"]:
            score("ifeval", x, "Example.")
        print(counts)
        return
    if any(
        os.getenv(v) for v in ("MUSE_ENGINE", "NEMO_PROFILE", "PLAN", "CRUCIBLE_MODEL")
    ):
        raise ValueError("unset conflicting launcher overrides")
    if flash:
        source, config, launcher = configure(args.profile)
        engine, mode = config["engine"], config["mode"]
        expected = label = config["model"]
        version = config["version"]
        revision = config.get("revision") or next(iter(config["sources"].values()))
        folder = source.parent.relative_to("results")
        if args.profile == "masterclass":
            os.environ["FLASH_QUALITY"] = "1"
    elif args.profile == "nemochonk":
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
    options = config["options"] if flash else bench.extra(engine, mode)
    if args.profile == "muse":
        # Quality uses the lowest supported effort, independently of speed.
        options["reasoning_effort"] = "low"
    if args.profile == "qwen4":
        options["chat_template_kwargs"] = {"enable_thinking": bool(full) or bounded}
    if bounded and not flash:
        options["reasoning_effort"] = "low"
    if full:
        options["reasoning_effort"] = "low" if args.low_unlimited else EFFORT[full]
    meta = {
        "engine": engine,
        "version": version,
        "mode": mode,
        "model": label,
        "revision": revision,
        "options": options,
        "profile": args.profile,
        "phases": {"quality": "running"},
        "counts": counts,
        "limits": {"context": CONTEXT[full]}
        if full
        else (BOUNDED if bounded else LIMITS),
        "temperature": 0,
        "concurrency": args.jobs,
        "script": digest(HERE.joinpath("run.py").read_text()),
        "fixtures": digest(HERE.joinpath("checksums").read_text()),
    }
    if flash:
        meta.update(config, concurrency=args.jobs, speed_source=str(source))
    if flash and (args.light or args.reuse or args.retry):
        meta["http_timeout_seconds"] = {"gpqa_diamond": 1200}
    if args.light:
        meta["selection"] = "strix-light-v1/0"
        meta["selection_sha256"] = digest(json.dumps(selected, sort_keys=True))
    if args.retry_length:
        base = args.retry_length
        original = json.loads((base / "run.json").read_text())
        if original["phases"] != {"quality": "complete"} or any(
            original.get(k) != meta[k]
            for k in (
                "engine",
                "model",
                "profile",
                "revision",
                "version",
                "mode",
                "limits",
                "counts",
                "temperature",
                "options",
                "fixtures",
            )
        ):
            raise ValueError("Incompatible bounded source")
        filtered = {}
        for task, items in tasks.items():
            rows = bench.rows(base / "quality" / f"{task}.jsonl")
            by_id = {r["id"]: r for r in rows}
            if (
                len(rows) != len(items)
                or len(by_id) != len(items)
                or any(
                    by_id[i]["prompt_sha256"] != digest(prompt)
                    for i, prompt, _ in items
                )
            ):
                raise ValueError("Source prompt mismatch")
            selected = [item for item in items if by_id[item[0]]["finish"] == "length"]
            if selected:
                filtered[task] = selected
        tasks = filtered
        meta["counts"] = counts = {k: len(v) for k, v in tasks.items()}
        meta["limits"] = {k: 2 * v for k, v in BOUNDED.items()}
        meta["length_retry_of"] = str(base)
    if args.misses:
        meta["selection"] = "incorrect_or_length"
        meta["baseline"] = str(baseline_path(args.profile))
    if args.retry:
        previous = json.loads((args.retry / "run.json").read_text())
        if previous["phases"]["quality"] != "failed":
            raise ValueError("retry requires a failed run")
        args.reuse.append(args.retry)
        meta["retry_of"] = args.retry.name
        meta["previous_seconds"] = (
            previous.get("previous_seconds", 0) + previous["elapsed_seconds"]
        )
    old = reuse(args.reuse, tasks, meta)
    if flash and not args.light and args.reuse:
        source_meta = json.loads((args.reuse[0] / "run.json").read_text())
        if source_meta.get("selection") == "strix-light-v1/0":
            meta["light_source"] = str(args.reuse[0])
    if args.retry and args.light:
        recover_saved(args.retry, previous, tasks, old, meta)
    meta["reused"] = {k: len(rows) for k, rows in old.items()}
    todo = {k: counts[k] - len(old[k]) for k in tasks}
    if args.plan or not any(todo.values()):
        print(
            json.dumps(
                {
                    "profile": args.profile,
                    "options": options,
                    "limits": meta["limits"],
                    "reused": meta["reused"],
                    "remaining": todo,
                }
            )
        )
        return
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
            with bench.endpoint(
                launcher if flash else engine, "speed", out, False
            ) as model:
                if model != expected:
                    raise ValueError(model)
                if args.profile in ("masterclass", "htr-155"):
                    ready = time.monotonic()
                    reply = post(
                        "/v1/chat/completions",
                        {
                            "model": model,
                            "messages": [{"role": "user", "content": "Hello"}],
                            "max_tokens": 16,
                            "temperature": 0,
                            "stream": False,
                            **options,
                        },
                        1800,
                    )
                    if not reply.get("choices"):
                        raise RuntimeError("Server failed the unscored readiness request")
                    meta["readiness_seconds"] = time.monotonic() - ready
                for k, items in tasks.items():
                    rows = []
                    with (out / (k + ".jsonl")).open("x", buffering=1) as log:
                        for row in collect(
                            model,
                            k,
                            items,
                            meta,
                            full,
                            old.get(k, []),
                            work,
                        ):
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
