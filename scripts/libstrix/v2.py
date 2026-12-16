"""Log the actual vLLM prompt scorer inputs and full causal logits."""

import hashlib
import json
import os
import subprocess
import urllib.request

from common.benchmark import BASE, endpoint, write
from fixtures import sha

MODULE = (
    "/opt/venv/lib/python3.14/site-packages/vllm/v1/worker/gpu/sample/prompt_logprob.py"
)
DIGEST = "7f53c4f1422a47519cdf3c9a94bece30be5e3db1849605cabe229108ce712883"
ANCHOR = "        prompt_token_ids, prompt_logprobs, prompt_ranks = ("
HOOK = """        from pathlib import Path
        import json
        marker = Path("/work/active")
        if marker.exists():
            if len(input_batch.req_ids) != 1 or computed_prefill[0] != 0:
                raise ValueError("expected one fresh prefill")
            n = int(prompt_lens[0])
            ids = input_batch.input_ids[:n].cpu().tolist()
            if input_batch.num_tokens != n or ids[1:] != prompt_logprobs_token_ids[:n-1].cpu().tolist():
                raise ValueError("chunked or misaligned prompt")
            prefix = Path("/work/window-" + str(int(marker.read_text())))
            prefix.with_suffix(".ids.json").write_text(json.dumps(ids))
            original = logits_fn
            cursor = 0

            def record(hidden):
                nonlocal cursor
                logits = original(hidden)
                if logits.shape[1] != 248320:
                    raise ValueError("unexpected vocabulary")
                count = min(len(logits), n - 1 - cursor)
                with prefix.with_suffix(".bin").open("xb" if cursor == 0 else "ab") as f:
                    logits[:count].detach().float().cpu().contiguous().numpy().tofile(f)
                cursor += count
                return logits

            logits_fn = record
"""


def instrument(work):
    image = "ghcr.io/asf0/strix-vllm:0.3.4"
    source = subprocess.check_output(
        [
            "podman",
            "run",
            "--rm",
            "--network",
            "none",
            "--entrypoint",
            "cat",
            image,
            MODULE,
        ]
    )
    text = source.decode()
    if hashlib.sha256(source).hexdigest() != DIGEST or text.count(ANCHOR) != 1:
        raise ValueError("unrecognized vLLM prompt scorer")
    patch = work / "prompt_logprob.py"
    patch.write_text(text.replace(ANCHOR, HOOK + ANCHOR))
    write(work / "hook.json", {"original": DIGEST, "instrumented": sha(patch)})


def dump(work, docs):
    instrument(work)
    os.environ["STRIX_V2_WORK"] = str(work.resolve())
    with endpoint("libstrix", "kld", work, False) as model:
        for doc in docs:
            w = doc["w"]
            body = {
                "model": model,
                "prompt": doc["ids"],
                "temperature": 0,
                "max_tokens": 1,
                "prompt_logprobs": 1,
                "add_special_tokens": False,
            }
            req = urllib.request.Request(
                BASE + "/v1/completions",
                json.dumps(body).encode(),
                {"Content-Type": "application/json"},
            )
            marker = work / "active"
            marker.write_text(str(w))
            with urllib.request.urlopen(req, timeout=600) as response:
                result = json.load(response)
            marker.unlink()
            write(work / f"window-{w}.json", result)
            usage = result["usage"]
            if (
                usage["prompt_tokens"] != len(doc["ids"])
                or usage["prompt_tokens_details"]["cached_tokens"] != 0
            ):
                raise ValueError(f"window {w}: cached or incomplete prompt")


def validate(work, rows):
    """Check position indexing against independently returned HTTP scores."""
    current = None
    for (w, pos), row in rows.items():
        if w != current:
            response = json.loads((work / f"window-{w}.json").read_text())
            scores = response["choices"][0]["prompt_logprobs"]
            current = w
        item = scores[pos]
        if (
            item[str(row["top1"])]["rank"] != 1
            or abs(item[str(row["target"])]["logprob"] - row["target_lp"]) > 1e-4
        ):
            raise ValueError(f"window {w} position {pos}: HTTP logprob mismatch")
