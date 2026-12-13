"""Time the six Qwen4 prompts via the libosmos chat API."""

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:18088"
NAMES = ("prose_4k", "code_4k", "prose_32k", "code_32k", "prose_128k", "code_128k")


def call(body, timeout=7200):
    req = urllib.request.Request(
        BASE + "/v1/chat/completions",
        json.dumps(body, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as f:
            return json.load(f), time.monotonic() - t0
    except urllib.error.HTTPError as e:
        return {
            "error": e.code,
            "body": e.read()[:500].decode(errors="replace"),
        }, time.monotonic() - t0


def payload(text, n):
    return {
        "model": "osmos-qwen4-35b-a3b-fp8",
        "messages": [{"role": "user", "content": text}],
        "temperature": 0,
        "top_p": 1,
        "max_tokens": n,
        "chat_template_kwargs": {"enable_thinking": False},
    }


def main():
    mode, out = sys.argv[1], Path(sys.argv[2])
    if mode != "suite":
        raise ValueError("expected suite")
    cases = [(n, Path("data/speed", n + ".txt").read_text(), 128) for n in NAMES]
    with out.open("a", buffering=1) as f:
        for name, text, n in cases:
            d, wall = call(payload(text, n))
            rec = {"name": name, "wall_s": wall}
            if "error" in d:
                rec["error"] = d
            else:
                ch = d["choices"][0]
                rec.update(
                    gen=ch["message"].get("content"),
                    finish=ch.get("finish_reason"),
                    usage=d.get("usage"),
                    timings=d.get("timings"),
                )
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(
                name,
                json.dumps({k: rec.get(k) for k in ("timings", "finish", "error")}),
                f"wall {wall:.2f}s",
                flush=True,
            )


if __name__ == "__main__":
    main()
