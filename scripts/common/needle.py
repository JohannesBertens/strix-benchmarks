"""Repeat the archived raw retrieval case with a shorter version for MBufo."""

import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from multi_needle import assess, build
from tokenizers import Tokenizer

engine, model, extra, folder = sys.argv[1:5]
out = Path(folder)
limit = 16
if len(sys.argv) > 5:
    size = int(sys.argv[5])
    out = out / f"multi-{size}k"
    out.mkdir()
    text, meta = build(Tokenizer.from_file("data/tokenizer.json"), size)
    (out / "fixture.json").write_text(json.dumps(meta, indent=2) + "\n")
    limit = 48
else:
    fixture = Path("data/retrieval")
    meta = json.loads((fixture / "needle.json").read_text())
    text = gzip.decompress((fixture / "needle.txt.gz").read_bytes()).decode()
    assert hashlib.sha256(text.encode()).hexdigest() == meta["sha256"]
path = out / "needle.json"
if engine in ("crucible", "mbufo"):
    tok = Tokenizer.from_file("data/tokenizer.json")
    ids = tok.encode(text, add_special_tokens=False).ids
    assert len(ids) == meta["tokens"]
    if engine == "mbufo":
        # Keep both the instruction and the key at approximately the original depth.
        offset = text.index(meta["key"])
        start = text.index("\n")
        text = (
            text[:start]
            + text[offset - 250000 : offset + 990000]
            + text[text.rindex("\nReturn only") :]
        )
        meta["tokens"] = len(tok.encode(text, add_special_tokens=False).ids)
        assert meta["tokens"] + 16 <= 262144 and text.count(meta["key"]) == 1
        (out / "fixture.json").write_text(
            json.dumps(
                {
                    "sha256": hashlib.sha256(text.encode()).hexdigest(),
                    "tokens": meta["tokens"],
                    "offset": text.index(meta["key"]),
                }
            )
        )
    else:
        work = out / "work"
        work.mkdir()
        f = work / "needle.ids"
        f.write_text(",".join(map(str, ids)) + "\n")
        exe = (
            Path(os.environ.get("CRUCIBLE_BIN", ".cache/crucible-v0.44.25"))
            / "crucible-qwen4"
        )
        ckpt = os.environ.get(
            "CRUCIBLE_MODEL",
            str(
                Path(os.environ["MODELS"])
                / "heni86/Qwen4-35B-A3B-exl3-4.0bpw-hq-mtp1207"
            ),
        )
        with (out / "server.log").open("w") as log:
            response = subprocess.check_output(
                [
                    exe,
                    "gen",
                    ckpt,
                    "--ids-file",
                    f,
                    "--ctx",
                    "1048576",
                    "--prefill",
                    "4096",
                    "--n",
                    str(limit),
                    "--spec",
                    "0",
                    "--lookup",
                    "0",
                    "--temperature",
                    "0",
                    "--presence-penalty",
                    "0",
                ],
                env=dict(os.environ, CRUCIBLE_PLE_HOST="1"),
                stderr=log,
                text=True,
            )
        (out / "needle.out").write_text(response)
        answer = tok.decode(
            [int(i) for i in re.search(r"ids: ([0-9 ]+)", response)[1].split()]
        )
        count, seconds = re.search(
            r"prefill (\d+) tok in ([.\d]+) s", response
        ).groups()
        assert int(count) == len(ids)
        path.write_text(
            json.dumps(
                {
                    "expected": len(ids),
                    "text": answer,
                    "prefill_s": float(seconds),
                    **assess(meta, answer),
                },
                indent=2,
            )
        )
        sys.exit(0)
body = dict(
    model=model,
    prompt=text,
    temperature=0,
    max_tokens=limit,
    stream=True,
    stream_options={"include_usage": True},
    **json.loads(extra),
)
if engine == "libstrix":
    body["add_special_tokens"] = False
chat = engine in ("loom", "libosmos")
if chat:
    body.pop("prompt")
    body["messages"] = [{"role": "user", "content": text}]
    body["top_p"] = 1
    if engine == "loom":
        body.pop("presence_penalty", None)
        body["top_k"] = 1
    else:
        body.pop("stream_options")
        body.pop("stream")
req = urllib.request.Request(
    "http://127.0.0.1:18088/v1/" + ("chat/" if chat else "") + "completions",
    json.dumps(body).encode(),
    {"Content-Type": "application/json"},
)
start = time.monotonic()
record = {"expected": meta["tokens"], "text": ""}
with urllib.request.urlopen(req, timeout=14400) as response:
    if engine == "libosmos":
        data = json.load(response)
        record.update(
            text=data["choices"][0]["message"]["content"],
            usage=data["usage"],
            timings=data["timings"],
        )
    for line in response:
        if not line.startswith(b"data:"):
            continue
        payload = line[5:].strip()
        if not payload or payload == b"[DONE]":
            continue
        event = json.loads(payload)
        if "error" in event:
            raise ValueError(event["error"])
        for k in ("timings", "usage"):
            if event.get(k):
                record[k] = event[k]
        for c in event.get("choices", []):
            if chat:
                c["text"] = c.get("delta", {}).get("content")
            if c.get("text"):
                record.setdefault("first_s", time.monotonic() - start)
                record["text"] += c["text"]
record["elapsed_s"] = time.monotonic() - start
record.update(assess(meta, record["text"]))
Path(path).write_text(json.dumps(record, indent=2) + "\n")
print(record)
observed = record.get("usage", {}).get("prompt_tokens") or record.get(
    "timings", {}
).get("prompt_n")
assert observed and (
    observed == meta["tokens"]
    or (engine == "libosmos" and meta["tokens"] <= observed <= 1048560)
)
if (
    engine == "libstrix"
    and record["usage"]["prompt_tokens_details"]["cached_tokens"] != 0
):
    raise ValueError("unexpected retrieval cache hit")
assert record["text"]
