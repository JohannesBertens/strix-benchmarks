#!/usr/bin/env python3
"""Collect FastAsFuck 1.8.0 top-k logprobs at the 1,180 canonical positions (teacher-forced, saved ids).

Request shape the probe found (faf-probe.txt, round 2): POST /v1/completions with
    {"model": ..., "prompt": <saved ids array>, "max_tokens": 1, "temperature": 0, "logprobs": 20}
-> choices[0].logprobs.top_logprobs[0] = {decoded token string: natural-log prob}, 20 entries. The server takes
`logprobs` as an integer in [0, 20] ("'logprobs' must be in [0, 20]" above that, "'logprobs' must be an integer,
got a boolean" for true) and rejects `top_logprobs` ("'top_logprobs' is only supported on chat completions"), so
bench_kld.py collect cannot be used unchanged: it always puts `top_logprobs` in the body. Row schema is
bench_kld.py's (w, p, off, name, shape, gen, dist, tokens, usage, actual_first) plus the server's `timings`.

    scripts/fastasfuck/benchmark.sh kld

Rows go to <out>.part as they arrive; a re-run skips rows that already have no `error`. The ordered <out> is
written at the end.

--flush: send a tiny unrelated request (the rerun script's warm prompt) before every row. Why: with `--prompt-cache
off` the server still reuses the previous request's KV prefix inside the slot (usage.prompt_tokens_details.cached_tokens
> 0 whenever the previous prompt is a prefix of the new one; 280/1,180 rows of the first run), and that path is not
numerically the cold prefill the canonical teacher was collected with (prompt cache disabled): in a repeat-request
check 13 of 14 rows changed between the two paths (KL20 up to 0.23) while cold rows were bit-identical 27/27. With
--flush every row must report cached_tokens = 0 (counted and reported; a non-zero row is retried).
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

CORPUS = "data/quality.jsonl"
FLUSH_PROMPT = "<|im_start|>user\nhi<|im_end|>\n<|im_start|>assistant\n<think></think>"


def cached_of(resp):
    return ((resp.get("usage") or {}).get("prompt_tokens_details") or {}).get(
        "cached_tokens"
    )


TOKENIZER = Path("data/tokenizer.json")

ap = argparse.ArgumentParser()
ap.add_argument("--url", default="http://127.0.0.1:18088")
ap.add_argument("--model", default="qwen4-35b-a3b")
ap.add_argument("--name", default="faf-180-q5ht4")
ap.add_argument("--out", required=True)
ap.add_argument("--topk", type=int, default=20)
ap.add_argument("--attempts", type=int, default=8)
ap.add_argument(
    "--flush",
    action="store_true",
    help="flush the slot with an unrelated request before every row (cold prefill)",
)
a = ap.parse_args()


def request(path, body):
    req = urllib.request.Request(
        a.url + path,
        data=json.dumps(body, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=600) as f:
            return json.load(f), time.monotonic() - t0
    except urllib.error.HTTPError as e:
        return {
            "error": e.code,
            "body": e.read()[:500].decode(errors="replace"),
        }, time.monotonic() - t0
    except Exception as e:  # transport error: retried below
        return {
            "error": "transport",
            "body": f"{type(e).__name__}: {e}",
        }, time.monotonic() - t0


from tokenizers import Tokenizer  # noqa: E402

tok = Tokenizer.from_file(str(TOKENIZER)) if TOKENIZER.exists() else None
rows = [json.loads(l) for l in open(CORPUS) if l.strip()]
out = Path(a.out)
part = Path(str(out) + ".part")
done = {}
if part.exists():
    for l in part.open():
        if l.strip():
            r = json.loads(l)
            if "error" not in r and len(r.get("dist") or {}) > 1:
                done[(r["w"], r["p"], r["off"])] = r
t0 = time.monotonic()
retried = failed = 0
flush_cached = []
not_cold = []
with part.open("a", buffering=1) as f:
    for i, r in enumerate(rows):
        key = (r["w"], r["p"], r["off"])
        if key in done:
            continue
        body = {
            "model": a.model,
            "prompt": r["ids"],
            "max_tokens": 1,
            "temperature": 0,
            "logprobs": a.topk,
        }
        resp, dt = None, None
        control = None
        for attempt in range(a.attempts):
            if a.flush:  # the WikiText prompts never start with <|im_start|>, so the row below cannot share a prefix
                fr, fdt = request(
                    "/v1/completions",
                    {
                        "model": a.model,
                        "prompt": FLUSH_PROMPT,
                        "max_tokens": 1,
                        "temperature": 0,
                    },
                )
                flush_cached.append(
                    ((fr.get("usage") or {}).get("prompt_tokens_details") or {}).get(
                        "cached_tokens", -1
                    )
                    if "error" not in fr
                    else -2
                )
            resp, dt = request("/v1/completions", body)
            if "error" not in resp and (not a.flush or cached_of(resp) == 0):
                # v1.8.0 engine.cpp stops before emitting logprobs on EOS.
                # sampler.cpp computes the top list from unscaled logits.
                # Change sampling only to elicit that list. Check the first
                # five greedy distributions against the alternate sampler.
                probs = resp["choices"][0].get("logprobs") or {}
                top = probs.get("top_logprobs")
                if top:
                    if control is not None:
                        if control != top[0]:
                            raise ValueError("Sampling changed the raw distribution")
                        break
                    if i >= 5 or attempt:
                        break
                    control = top[0]
                body.update(temperature=2, top_k=0, top_p=1, seed=100 + attempt)
            retried += 1
            time.sleep(2 * (attempt + 1))
        rec = {
            "w": r["w"],
            "p": r["p"],
            "off": r["off"],
            "name": a.name,
            "shape": "completions",
            "req": {
                "path": "/v1/completions",
                "prompt": "saved ids array",
                "max_tokens": 1,
                "temperature": body["temperature"],
                **{k: body[k] for k in ("top_p", "top_k", "seed") if k in body},
                "logprobs": a.topk,
            },
        }
        if "error" in resp:
            rec["error"] = resp
            failed += 1
        else:
            ch = resp["choices"][0]
            lp = ch.get("logprobs") or {}
            tl = lp.get("top_logprobs")
            rec["gen"] = ch.get("text") or ""
            rec["dist"] = (
                dict(tl[0])
                if isinstance(tl, list) and tl and isinstance(tl[0], dict)
                else {}
            )
            rec["tokens"] = lp.get("tokens")
            rec["token_logprobs"] = lp.get("token_logprobs")
            rec["usage"] = resp.get("usage")
            if body["temperature"] and rec["dist"]:
                rec["sampled"] = rec["gen"]
                rec["gen"] = max(rec["dist"], key=rec["dist"].get)
                rec["control_verified"] = control is not None
            rec["timings"] = resp.get("timings")
            rec["cached_tokens"] = cached_of(resp)
            if tok is not None:
                rec["actual_first"] = tok.decode(
                    tok.encode(r["actual"], add_special_tokens=False).ids[:1]
                )
            done[key] = rec
        rec["wall_s"] = round(dt, 4)
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if a.flush and "error" not in rec and rec["cached_tokens"] != 0:
            not_cold.append([r["w"], r["p"], r["off"], rec["cached_tokens"]])
        if (i + 1) % 100 == 0:
            print(
                f"{i + 1}/{len(rows)} {time.monotonic() - t0:.0f}s errors_so_far={failed}",
                file=sys.stderr,
                flush=True,
            )

ordered = []
for r in rows:
    key = (r["w"], r["p"], r["off"])
    if key in done:
        d = dict(done[key])
        ordered.append(d)
    elif part.exists():
        for l in part.open():
            if l.strip() and (lambda x: (x["w"], x["p"], x["off"]) == key)(
                json.loads(l)
            ):
                d = json.loads(l)
                ordered.append(d)
                break
with out.open("w") as f:
    for d in ordered:
        f.write(json.dumps(d, ensure_ascii=False) + "\n")
print(
    json.dumps(
        {
            "out": str(out),
            "rows": len(ordered),
            "corpus_rows": len(rows),
            "ok": len(done),
            "failed": failed,
            "flush": a.flush,
            "flush_requests": len(flush_cached),
            "flush_cached_tokens_values": sorted(set(flush_cached)),
            "rows_not_cold_after_retries": not_cold,
            "retries": retried,
            "wall_s": round(time.monotonic() - t0, 1),
            "attempts_per_row": a.attempts,
            "topk": a.topk,
            "url": a.url,
            "model": a.model,
            "name": a.name,
        }
    )
)
