"""Measure overlapping SSE decoding using the four checked-in prompt fixtures."""

import argparse
import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path("data/waves")
WAVES = dict(
    A=[0, 1],
    B=[2, 3],
    C=[1, 0],
    D=[3, 2],
    E=[0, 1, 2, 3],
    F=[3, 2, 1, 0],
    G=[0, 1, 2, 3, 4, 5, 6, 7],
    H=list(range(16)),
)  # G: C8, H: C16 - the four fixtures repeated; lane N uses fixture N % 4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("base", "model", "engine", "mode", "out"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument(
        "--api", choices=["raw", "chat-raw", "chat", "native"], default="raw"
    )
    parser.add_argument("--extra-json", default="{}")
    parser.add_argument("--waves", default="ABCDEF")
    parser.add_argument("--continuation", choices=["32k", "control"])
    parser.add_argument("--wave-tokenizer", default="data/tokenizer.json")
    parser.add_argument("--input-ids", action="store_true")
    args = parser.parse_args()
    fixtures = json.loads((HERE / "prompts.json").read_text())
    flash_server = args.engine in ("htr-155", "ds-loom", "fitq2", "hy-osmos", "masterclass", "crown")
    native_chat = (args.api == "chat" and flash_server) or bool(
        os.getenv("NEMO_PROFILE") or os.getenv("MUSE_ENGINE")
    )
    counts = {} if native_chat else json.loads((HERE / "token-counts.json").read_text())
    limit = 512
    if args.continuation:
        from long_waves import SIZES, prompts
        from long_waves import prompt as continuation

        extended = prompts(
            args.continuation,
            args.wave_tokenizer,
            added_tokens=int(args.engine == "htr-155"),
        )
        input_tokens, limit = SIZES[args.continuation]
    if args.input_ids:
        from tokenizers import Tokenizer

        tokenizer = Tokenizer.from_file(args.wave_tokenizer)
    failed = False
    for wave in args.waves:
        lanes = WAVES[wave]
        barrier = threading.Barrier(len(lanes), timeout=30)
        origin = time.monotonic()

        def run(lane):
            key = wave + str(lane)
            content = f"Run {key}.\n" + fixtures[lane % 4]["content"]
            prompt = (
                "<|im_start|>user\n"
                + content
                + "<|im_end|>\n<|im_start|>assistant\n<think></think>"
            )
            if args.continuation:
                prompt = continuation(key, extended[lane % 4])
            route = "/v1/completions"
            body = dict(
                model=args.model,
                max_tokens=limit,
                temperature=0,
                stream=True,
                stream_options={"include_usage": True},
            )
            if args.api.startswith("chat"):
                route = "/v1/chat/completions"
                body["messages"] = [
                    dict(
                        role="user",
                        content=prompt if args.api == "chat-raw" else content,
                    )
                ]
            else:
                body["prompt"] = (
                    tokenizer.encode(prompt, add_special_tokens=False).ids
                    if args.input_ids
                    else prompt
                )
                if args.api == "native":
                    route = "/completion"
                    body.pop("stream_options")
                    body["n_predict"] = body.pop("max_tokens")
            body.update(json.loads(args.extra_json))
            ck = (
                key if key in counts else f"A{lane % 4}"
            )  # G lanes 4-7 count as their fixture's
            expected = (
                None
                if native_chat
                else (input_tokens if args.continuation else counts[ck])
            )
            if expected is not None and expected + limit > (
                36864 if args.continuation else 5000
            ):
                raise ValueError(f"{key} exceeds context capacity")
            req = urllib.request.Request(
                args.base.rstrip("/") + route,
                json.dumps(body).encode(),
                {"Content-Type": "application/json", "Accept": "text/event-stream"},
            )
            row = {"lane": lane, "expected": expected}
            if args.continuation:
                row["prompt_sha256"] = hashlib.sha256(prompt.encode()).hexdigest()
            pieces = []
            usage, timings, strix = {}, {}, {}
            barrier.wait()
            row["start"] = time.monotonic() - origin
            try:
                with urllib.request.urlopen(
                    req,
                    timeout=900
                    if os.getenv("MUSE_ENGINE") or flash_server
                    else (600 if args.continuation else 300),
                ) as response:
                    for line in response:
                        if not line.startswith(b"data:"):
                            continue
                        raw = line[5:].strip()
                        if not raw or raw == b"[DONE]":
                            continue
                        event = json.loads(raw)
                        if event.get("error"):
                            raise ValueError(event["error"])
                        choice = (event.get("choices") or [{}])[0]
                        delta = choice.get("delta") or {}
                        piece = (
                            choice.get("text")
                            or delta.get("content")
                            or delta.get("reasoning_content")
                            or delta.get("reasoning")
                            or event.get("content")
                        )
                        if piece:
                            now = time.monotonic() - origin
                            row.setdefault("first", now)
                            row["last"] = now
                            pieces.append(piece)
                        usage.update(event.get("usage") or {})
                        strix.update(event.get("strix") or {})
                        timings.update(event.get("timings") or {})
                        if choice.get("finish_reason") or event.get("stop_type"):
                            row["finish"] = choice.get("finish_reason") or event.get(
                                "stop_type"
                            )
                row.update(
                    usage=usage,
                    timings=timings,
                    strix=strix,
                    chunks=len(pieces),
                    sha256=hashlib.sha256("".join(pieces).encode()).hexdigest(),
                )
                row["output"] = usage.get(
                    "completion_tokens", timings.get("predicted_n")
                )
                row["input"] = usage.get("prompt_tokens", timings.get("prompt_n"))
                if args.continuation and (
                    row["input"] != expected or row["output"] != limit
                ):
                    raise ValueError(
                        f"Expected {expected}/{limit} tokens, got {row['input']}/{row['output']}"
                    )
                if (
                    not pieces
                    or (native_chat and (row["input"] or 0) <= 0)
                    or not (0 < (row["output"] or 0) <= limit)
                    or (
                        not args.continuation
                        and (row["input"] or expected) + limit > 5000
                    )
                ):
                    raise ValueError("missing stream text or invalid token counts")
            except urllib.error.HTTPError as error:
                row["error"] = (
                    f"{error.code}: " + error.read().decode(errors="replace")[:800]
                )
            except Exception as error:
                row["error"] = str(error)
            row["end"] = time.monotonic() - origin
            return row

        with ThreadPoolExecutor(max_workers=len(lanes)) as pool:
            rows = list(pool.map(run, lanes))
        record = dict(
            engine=args.engine,
            mode=args.mode,
            model=args.model,
            api=args.api,
            wave=wave,
            concurrency=len(rows),
            requests=rows,
        )
        errors = [r["error"] for r in rows if "error" in r]
        if errors:
            failed = True
        else:
            record["decode_tokens"] = sum(r["output"] - 1 for r in rows)
            record["decode_seconds"] = max(r["last"] for r in rows) - min(
                r["first"] for r in rows
            )
            record["elapsed"] = max(r["end"] for r in rows) - min(
                r["start"] for r in rows
            )
            record["peak_overlap"] = max(
                sum(s["first"] <= r["first"] <= s["last"] for s in rows) for r in rows
            )
        with open(args.out, "a") as output:
            print(json.dumps(record), file=output)
        print(
            args.engine, args.mode, wave, errors or record["decode_seconds"], flush=True
        )
        if errors:
            break
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
