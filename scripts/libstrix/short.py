"""Resident 8k profile. Time the two matching prompts using streamed output."""

import json
import sys
import time
import urllib.request
from pathlib import Path

model, dest = sys.argv[1:]
with open(dest, "x") as log:
    for case in ("prose_4k", "code_4k"):
        req = urllib.request.Request(
            "http://127.0.0.1:18088/v1/completions",
            json.dumps(
                dict(
                    model=model,
                    prompt=Path("data/speed", case + ".txt").read_text(),
                    temperature=0,
                    max_tokens=128,
                    ignore_eos=True,
                    stream=True,
                    stream_options={"include_usage": True},
                )
            ).encode(),
            {"Content-Type": "application/json"},
        )
        start = time.monotonic()
        text = []
        usage = {}
        with urllib.request.urlopen(req, timeout=600) as response:
            for line in response:
                if not line.startswith(b"data:"):
                    continue
                payload = line[5:].strip()
                if payload == b"[DONE]":
                    break
                event = json.loads(payload)
                if event.get("error"):
                    raise RuntimeError(event["error"])
                usage.update(event.get("usage") or {})
                for choice in event.get("choices", []):
                    if choice.get("text"):
                        last = time.monotonic()
                        if not text:
                            first = last
                        text.append(choice["text"])
        if len(text) < 2:
            raise RuntimeError("no timed decode")
        print(
            json.dumps(
                dict(
                    case=case,
                    usage=usage,
                    text="".join(text),
                    ttft=first - start,
                    prefill_tps=usage["prompt_tokens"] / (first - start),
                    decode_tps=(usage["completion_tokens"] - 1) / (last - first),
                )
            ),
            file=log,
            flush=True,
        )
