import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from tokenizers import Tokenizer

base = os.environ.get("BASE", "http://127.0.0.1:18088")
model = os.environ["MODEL"]
tok = Tokenizer.from_file("data/tokenizer.json")


def call(path, obj):
    data = json.dumps(obj, ensure_ascii=False).encode()
    req = urllib.request.Request(
        base + path, data=data, headers={"Content-Type": "application/json"}
    )
    return urllib.request.urlopen(req, timeout=2400)


def payload(prompt, n=1, stream=False):
    return {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "top_p": 1,
        "top_k": 1,
        "max_tokens": n,
        "stream": stream,
        "stream_options": {"include_usage": True} if stream else None,
    }


def bench(p, n):
    start = time.monotonic()
    first = None
    last = None
    finish = None
    response_id = None
    chunks = []
    usage = None
    with call("/v1/chat/completions", payload(p, n, True)) as f:
        for line in f:
            if not line.startswith(b"data: "):
                continue
            d = line[6:].strip()
            if d == b"[DONE]":
                break
            obj = json.loads(d)
            response_id = obj.get("id") or response_id
            choices = obj.get("choices") or []
            if choices:
                finish = choices[0].get("finish_reason") or finish
                delta = choices[0].get("delta") or {}
                content = (delta.get("content") or "") + (
                    delta.get("reasoning_content") or ""
                )
                if content:
                    now = time.monotonic()
                    if first is None:
                        first = now
                    last = now
                    chunks.append(content)
            if obj.get("usage"):
                usage = obj["usage"]
    end = time.monotonic()
    return {
        "id": response_id,
        "elapsed": end - start,
        "ttft": first - start if first else None,
        "decode_wall": last - first if first and last else None,
        "finish_reason": finish,
        "content": "".join(chunks),
        "usage": usage,
    }


mode, out = sys.argv[1], Path(sys.argv[2])
if mode != "suite":
    raise ValueError("expected suite")
with out.open("x", buffering=1) as log:
    for name in (
        "prose_4k",
        "code_4k",
        "prose_32k",
        "code_32k",
        "prose_128k",
        "code_128k",
    ):
        prompt = Path("data/speed", name + ".txt").read_text()
        result = bench(prompt, 128)
        record = dict(
            name=name,
            expected_tokens=len(tok.encode(prompt, add_special_tokens=False).ids),
            result=result,
        )
        print(json.dumps(record, ensure_ascii=False), file=log)
