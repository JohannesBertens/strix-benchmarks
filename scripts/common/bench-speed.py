"""One warmed speed suite. All rates use client-observed streaming timestamps."""

import argparse
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from benchmark import cached_tokens

CASES = ("prose_4k", "code_4k", "prose_32k", "code_32k", "prose_128k", "code_128k")
WARMUP = "List the numbers from one through fifty in words, separated by commas."


def request(args, prompt, limit):
    body = {
        "model": args.model,
        "max_tokens": limit,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if (
        os.getenv("NEMO_PROFILE")
        or os.getenv("MUSE_ENGINE")
        or args.engine
        in (
            "loom",
            "flash",
            "hy41",
            "htr",
            "ds-loom",
            "hy-osmos",
            "fastasfuck",
            "strix-qwen4",
            "brane",
            "libosmos",
        )
    ):
        route = "/v1/chat/completions"
        body.update(messages=[{"role": "user", "content": prompt}], top_p=1)
        if (
            args.engine not in ("libosmos", "flash")
            and not os.getenv("NEMO_PROFILE")
            and not os.getenv("MUSE_ENGINE")
        ):
            body["top_k"] = 1
        else:
            body.update(args.extra_json)
    else:
        route = "/v1/completions"
        body.update(prompt=prompt)
        if args.engine == "crucible":
            body.update(args.extra_json)
            if body.get("spec") and os.getenv("FULL_HEAD") == "1":
                body["draft_head"] = "full"
        else:
            body["ignore_eos"] = True
            if args.engine != "libstrix":
                body.update(cache_prompt=False)
                if args.engine not in ("superroc", "snailgufo"):
                    body["cache_persist"] = False
                body.update(args.extra_json)
    return urllib.request.Request(
        args.base + route,
        json.dumps(body).encode(),
        {"Content-Type": "application/json", "Accept": "text/event-stream"},
    )


def measure(req, row):
    pieces = []
    usage, timings = {}, {}
    row.update(usage=usage, timings=timings, timing="client")
    start = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=7200) as response:
            for line in response:
                if not line.startswith(b"data:"):
                    continue
                data = line[5:].strip()
                if data == b"[DONE]":
                    break
                if not data:
                    continue
                event = json.loads(data)
                if event.get("error"):
                    raise ValueError(event["error"])
                choice = (event.get("choices") or [{}])[0]
                delta = choice.get("delta") or {}
                text = (
                    choice.get("text")
                    or delta.get("content")
                    or delta.get("reasoning_content")
                    or delta.get("reasoning")
                )
                if text:
                    last = time.monotonic() - start
                    row.setdefault("ttft", last)
                    pieces.append(text)
                if choice.get("finish_reason"):
                    row["finish"] = choice["finish_reason"]
                count = cached_tokens(event)
                if count is not None:
                    row["cached"] = max(row.get("cached", 0), count)
                usage.update(event.get("usage") or {})
                timings.update(event.get("timings") or {})
            else:
                if not row.get("finish"):
                    raise ValueError("truncated stream")
    except urllib.error.HTTPError as error:
        raise ValueError(
            f"{error.code}: {error.read(600).decode(errors='replace')}"
        ) from error
    finally:
        row.update(
            wall_s=time.monotonic() - start, text="".join(pieces), chunks=len(pieces)
        )
    n = usage.get("prompt_tokens", timings.get("prompt_n"))
    m = usage.get("completion_tokens", timings.get("predicted_n"))
    if type(n) is not int or n <= 0 or type(m) is not int or not 1 < m <= row["limit"]:
        raise ValueError("missing or invalid stream token counts")
    if len(pieces) < 2 or not 0 < row["ttft"] < last:
        raise ValueError("no timed decode")
    row.update(
        input_tokens=n,
        output_tokens=m,
        decode_wall=last - row["ttft"],
        draft_tokens=usage.get("draft_tokens", timings.get("draft_n")),
        draft_accepted=usage.get(
            "draft_tokens_accepted", timings.get("draft_n_accepted")
        ),
    )
    row["prefill_tps"] = n / row["ttft"]
    row["decode_tps"] = (m - 1) / row["decode_wall"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--base", default="http://127.0.0.1:18088")
    parser.add_argument("--model", default="bench")
    parser.add_argument("--engine", default="raw")
    parser.add_argument("--extra-json", type=json.loads, default="{}")
    parser.add_argument("--repeat", type=int)
    parser.add_argument("--size", choices=("4k", "32k", "128k"))
    parser.add_argument("--short", action="store_true", help="only run the 4k cases")
    args = parser.parse_args()
    # Older standalone clients take a JSONL filename and use an attached server.
    standalone = args.repeat is None
    measured = args.out if standalone else args.out / "speed.jsonl"
    warmup = (
        args.out.with_suffix(".warmup.jsonl")
        if standalone
        else args.out / "warmup.jsonl"
    )
    if standalone and (measured.exists() or warmup.exists()):
        raise FileExistsError("choose a fresh speed capture path")
    cases = CASES[:2] if args.short else CASES
    if args.size:
        if (
            args.short
            or args.model != "qwen3.8-flash-next"
            or args.engine != "crucible"
        ):
            parser.error("--size requires a full Crucible Flash-Next suite")
        cases = tuple(c for c in CASES if c.endswith("_" + args.size))
    for name in ("warmup", *cases):
        warm = name == "warmup"
        prompt = WARMUP if warm else Path("data/speed", name + ".txt").read_text()
        row = {
            "model": args.model,
            "case": name,
            "repeat": args.repeat or 1,
            "limit": 16 if warm else 128,
        }
        if os.getenv("MUSE_ENGINE") and not warm:
            from muse import body

            prompt = body(name, prompt)
            row["prompt_sha256"] = hashlib.sha256(prompt.encode()).hexdigest()
        if (args.engine in {"flash", "hy41", "htr", "ds-loom", "hy-osmos"} or os.getenv("NEMO_PROFILE")) and not warm:
            from nano import message

            prompt = message(prompt)
            row["prompt_sha256"] = hashlib.sha256(prompt.encode()).hexdigest()
        if args.model == "qwen3.8-flash-next" and not warm:
            row["prompt_sha256"] = hashlib.sha256(prompt.encode()).hexdigest()
        path = warmup if warm else measured
        with path.open("a") as log:
            try:
                measure(request(args, prompt, row["limit"]), row)
                if standalone and not warm and row.get("cached"):
                    raise ValueError(f"{name}: cached tokens in cold speed test")
            except Exception as error:
                row["error"] = str(error)
                raise
            finally:
                print(json.dumps(row, ensure_ascii=False), file=log)


if __name__ == "__main__":
    main()
