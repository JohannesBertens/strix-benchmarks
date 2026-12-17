"""Collect top-k distributions on the canonical raw prefixes."""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

CORPUS = Path("data/quality.jsonl")
TOKENIZER = Path("data/tokenizer.json")


def request(base, path, body, timeout=2400):
    req = urllib.request.Request(
        base + path,
        data=json.dumps(body, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as f:
            return json.load(f)
    except urllib.error.HTTPError as e:
        return {"error": e.code, "body": e.read()[:500].decode(errors="replace")}


def dist(entries, index=0, tok=None):
    """{token: logprob} from one chat-completion logprobs entry (chosen + top_logprobs). Crucible names tokens by
    `token_id` only; those are decoded with `tok` (the Qwen4 tokenizer) so they key like every other server."""
    out = {}
    if not entries:
        return out
    entry = entries[index] if isinstance(entries, list) else entries
    if not isinstance(entry, dict):
        return out
    name = lambda d: (
        d["token"]
        if d.get("token") is not None
        else (
            tok.decode([d["token_id"]])
            if d.get("token_id") is not None and tok is not None
            else None
        )
    )
    lp = entry.get("logprob")
    if lp is not None and name(entry) is not None:
        out[name(entry)] = lp
    for t in entry.get("top_logprobs") or []:
        k = name(t)
        tlp = t.get("logprob")
        if tlp is not None and k is not None and (k not in out or tlp > out[k]):
            out[k] = tlp
    return out


def collect(a):
    tok = None
    if TOKENIZER.exists():
        from tokenizers import Tokenizer

        tok = Tokenizer.from_file(str(TOKENIZER))
    rows = [json.loads(l) for l in CORPUS.open()]
    if a.limit:
        rows = rows[: a.limit]
    out = Path(a.out)
    done = set()
    if out.exists() and a.resume:
        done = {
            (json.loads(l)["w"], json.loads(l)["p"], json.loads(l)["off"])
            for l in out.open()
            if l.strip()
        }
    t0 = time.monotonic()
    with out.open("a", buffering=1) as f:
        for i, r in enumerate(rows):
            key = (r["w"], r["p"], r["off"])
            if key in done:
                continue
            rec = {
                "w": r["w"],
                "p": r["p"],
                "off": r["off"],
                "name": a.name,
                "shape": a.api,
            }
            if a.api == "chat":
                # the continuation check's request (one user message; the template's scored position)
                body = {
                    "model": a.model,
                    "messages": [{"role": "user", "content": r["prompt"]}],
                    "temperature": 0,
                    "top_p": 1,
                    "max_tokens": 1,
                }
                if (
                    not a.no_logprobs
                ):  # (libosmos refuses top_logprobs: its rows carry `gen` only)
                    body.update(logprobs=True, top_logprobs=a.topk)
                body.update(json.loads(a.extra_json))
                resp = request(a.url, "/v1/chat/completions", body)
                if "error" not in resp:
                    ch = resp["choices"][0]
                    m = ch.get("message") or {}
                    rec["gen"] = (m.get("content") or "") + (
                        m.get("reasoning_content") or ""
                    )  # one token, whichever field
                    rec["dist"] = dist((ch.get("logprobs") or {}).get("content"), 0)
            else:
                # raw continuation: the bare prefix (text, or its IDs with --prompt-ids), no template - the shape the
                # 253-275 hit rows used. /v1/completions with logprobs: vLLM, llama.cpp-style and Gufo-style servers.
                # OpenAI shape (logprobs: true + top_logprobs: N); llama.cpp/Gufo/PaoAI/vLLM also accept logprobs: N, Halogen
                # only this one (logprobs: N leaves top_logprobs empty on /v1/completions)
                body = {
                    "model": a.model,
                    "temperature": 0,
                    "max_tokens": 1,
                    "logprobs": True,
                    "top_logprobs": a.topk,
                }
                body["prompt"] = r["ids"] if a.prompt_ids else r["prompt"]
                body.update(json.loads(a.extra_json))
                if a.name == "superroc":
                    body.pop("top_logprobs", None)
                    body["logprobs"] = a.topk
                    body["ignore_eos"] = True
                resp = request(a.url, "/v1/completions", body)
                if "error" in resp and "top_logprobs" in str(resp.get("body", "")):
                    # llama.cpp-style servers (Gufo edge, MBufo): logprobs: N is the only accepted spelling
                    body.pop("top_logprobs")
                    body["logprobs"] = a.topk
                    resp = request(a.url, "/v1/completions", body)
                if "error" not in resp:
                    ch = resp["choices"][0]
                    rec["gen"] = ch.get("text") or ""
                    lp = ch.get("logprobs") or {}
                    top = lp.get("top_logprobs")
                    rec["dist"] = (
                        dict(top[0] or {}) if isinstance(top, list) and top else {}
                    )
                    if not rec["dist"]:
                        rec["dist"] = dist(lp.get("content"), 0, tok)
                    rec["tokens"] = lp.get("tokens")
            if "error" in resp:
                rec["error"] = resp
            else:
                rec["usage"] = resp.get("usage")
                if tok is not None and "actual" in r:
                    rec["actual_first"] = tok.decode(
                        tok.encode(r["actual"], add_special_tokens=False).ids[:1]
                    )
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if (i + 1) % 100 == 0:
                print(
                    f"{i + 1}/{len(rows)} {time.monotonic() - t0:.0f}s",
                    file=sys.stderr,
                    flush=True,
                )


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--url", default="http://127.0.0.1:18088")
    c.add_argument("--model", required=True)
    c.add_argument("--name", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--topk", type=int, default=20)
    c.add_argument("--limit", type=int, default=0)
    c.add_argument("--resume", action="store_true")
    c.add_argument("--no-logprobs", action="store_true")
    c.add_argument("--extra-json", default="{}")
    c.add_argument("--api", choices=["chat", "completions"], default="chat")
    c.add_argument(
        "--prompt-ids",
        action="store_true",
        help="completions: send the saved token IDs, not the text",
    )
    c.set_defaults(fn=collect)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
