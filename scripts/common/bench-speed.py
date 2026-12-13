"""Six-prompt speed suite over /v1/completions: the raw fixtures in data/speed,
128 greedy tokens each, server-reported usage/timings kept verbatim.

    scripts/gufo/benchmark.sh speed

Every Qwen4 engine that takes raw text on the OpenAI completions route (Halogen, Gufo, MBufo,
Crucible server, FastAsFuck) is timed with this one client, so a row can be compared with the
Gufo cells of results.md's "December 9 MTP rerun" (same request body, same fields).
"""

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

CASES = ("prose_4k", "code_4k", "prose_32k", "code_32k", "prose_128k", "code_128k")
FIXTURES = Path("data/speed")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out")
    ap.add_argument("--base", default="http://127.0.0.1:18088")
    ap.add_argument("--model", default="bench")
    ap.add_argument("--extra-json", default="{}")
    args = ap.parse_args()
    with open(args.out, "a", buffering=1) as out:
        for name in CASES:
            text = (FIXTURES / f"{name}.txt").read_text()
            body = {
                "model": args.model,
                "prompt": text,
                "max_tokens": 128,
                "temperature": 0,
                "ignore_eos": True,
                "cache_prompt": False,
                "cache_persist": False,
            }
            body.update(json.loads(args.extra_json))
            req = urllib.request.Request(
                args.base + "/v1/completions",
                json.dumps(body).encode(),
                {"Content-Type": "application/json"},
            )
            t = time.monotonic()
            try:
                r = json.load(urllib.request.urlopen(req, timeout=3600))
            except urllib.error.HTTPError as e:
                rec = {
                    "case": name,
                    "error": f"{e.code}: " + e.read().decode(errors="replace")[:600],
                }
                print(json.dumps(rec), file=out, flush=True)
                continue
            wall = time.monotonic() - t
            u, tm = r.get("usage", {}), r.get("timings", {})
            pre = u.get("prompt_tokens_per_second") or tm.get("prompt_per_second")
            dec = u.get("completion_tokens_per_second") or tm.get(
                "predicted_per_second"
            )
            rec = {
                "case": name,
                "input_tokens": u.get("prompt_tokens", tm.get("prompt_n")),
                "output_tokens": u.get("completion_tokens", tm.get("predicted_n")),
                "cached": u.get("cached_tokens", tm.get("cache_n")),
                "prefill_tps": pre,
                "decode_tps": dec,
                "draft_tokens": u.get("draft_tokens", tm.get("draft_n")),
                "draft_accepted": u.get(
                    "draft_tokens_accepted", tm.get("draft_n_accepted")
                ),
                "finish": r["choices"][0].get("finish_reason"),
                "text": r["choices"][0]["text"],
                "wall_s": wall,
                "timings": tm,
                "usage": u,
            }
            print(json.dumps(rec), file=out, flush=True)
            print(
                f"{name:11s} in {rec['input_tokens']} pp {pre and round(pre)} decode {dec and round(dec, 1)} "
                f"wall {wall:.2f}s",
                flush=True,
            )


if __name__ == "__main__":
    main()
