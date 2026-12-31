"""Loopback image smoke tests and repeated-prefix measurements, separate from cold speed."""

import argparse
import base64
import datetime
import fcntl
import hashlib
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

import benchmark as b
from muse import osmos_build

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def call(path, body=None):
    req = urllib.request.Request(
        b.BASE + path,
        data=json.dumps(body).encode() if body else None,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as response:
        return json.load(response)


def sample(model, name, messages, muse, out):
    request = {
        "model": model,
        "messages": messages,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
        "max_tokens": 512 if muse else 32,
    }
    if muse:
        request["reasoning_effort"] = "low"
    else:
        request["thinking"] = {"type": "disabled"}
    req = urllib.request.Request(
        b.BASE + "/v1/chat/completions",
        data=json.dumps(request).encode(),
        headers={"Content-Type": "application/json"},
    )
    start = time.monotonic()
    answer, first, usage, finish = "", None, {}, None
    with urllib.request.urlopen(req, timeout=180) as stream:
        for line in stream:
            if not line.startswith(b"data:") or line.strip() == b"data: [DONE]":
                continue
            data = json.loads(line[5:])
            if data.get("error"):
                raise RuntimeError(data["error"])
            usage = data.get("usage") or usage
            for choice in data.get("choices") or []:
                content = choice["delta"].get("content") or ""
                if content and first is None:
                    first = time.monotonic() - start
                answer += content
                finish = choice.get("finish_reason") or finish
    row = {
        "case": name,
        "first_text_s": first,
        "wall_s": time.monotonic() - start,
        "text": answer,
        "usage": usage,
        "finish": finish,
        "request_sha256": hashlib.sha256(req.data).hexdigest(),
    }
    with (out / "requests.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")
    print(row, flush=True)
    if not answer.strip():
        raise ValueError(f"{name}: no answer")
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=["htr", "muse"])
    parser.add_argument(
        "--long-images",
        action="store_true",
        help="Repeat images followed by a longer text block",
    )
    args = parser.parse_args()
    muse = args.profile == "muse"
    models = Path(os.environ.get("MODELS", Path.home() / "models"))
    if muse:
        engine, family = "libosmos", "muse-glimmer-1.5/libosmos"
        os.environ.update(MUSE_ENGINE=engine, MODE="dflash2", MUSE_VISION_PROBE="1")
        meta = osmos_build()
        proj = (
            models
            / "muse-glimmer-1.5/osmos/.hf/meta-models--Muse-Glimmer-1.5-30B-GGUF/mmproj-Muse-Glimmer-1.5-30B-INT4.gguf"
        )
        with proj.open("rb") as f:
            meta["projector_sha256"] = hashlib.file_digest(f, "sha256").hexdigest()
        if (
            meta["projector_sha256"]
            != "7b7ccaf0d05732d42c6c41add16616086cffdf426c7c55b9460db82429da2827"
        ):
            raise ValueError("Unexpected Muse projector")
    else:
        from htr.measure import BINARY, BUILD, SHA, VERSION

        engine, family = "htr", "deepseek-1214/htr-155"
        if hashlib.sha256(BINARY.read_bytes()).hexdigest() != SHA:
            raise ValueError("Unexpected HTR build")
        meta = {
            "version": VERSION,
            "build": BUILD,
            "binary_sha256": SHA,
            "prefix_cache_mib": 1024,
        }
        os.environ.update(MODE="ar", HTR_CONTEXT="196608")
    icons = Path("/usr/share/swcatalog/icons/fedora/128x128")
    images = {
        key: (icons / f"org.gnome.{key}.png").read_bytes()
        for key in ("Calculator", "Chess")
    }
    meta.update(
        engine=engine,
        phases={"vision": "running"},
        long_images=args.long_images,
        images={k: hashlib.sha256(v).hexdigest() for k, v in images.items()},
    )
    with Path("results/.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        b.unoccupied()
        if not b.gpu_clients_idle():
            raise RuntimeError("GPU busy")
        root = (
            Path("results")
            / family
            / datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S.%fZ")
        )
        out = root / "vision"
        out.mkdir(parents=True)
        print(root, flush=True)
        b.write(root / "run.json", meta)
        try:
            with b.endpoint(engine, "speed" if muse else "reuse", out, False) as model:
                meta["model"] = model
                if not muse:
                    health = call("/health")
                    if not (
                        health["engram_ready"]
                        and health["dspark_ready"]
                        and health["vision_ready"]
                        and health["prefix_cache_mib"] == 1024
                    ):
                        raise RuntimeError(health)
                    from tokenizers import Tokenizer

                    tok = Tokenizer.from_file(str(models / family / "tokenizer.json"))
                    text = "V5 trial. " + "".join(
                        f"Record {i}: The blue boat is moored at the western pier.\n"
                        for i in range(250)
                    )
                    ids = tok.encode(text, add_special_tokens=False).ids
                    end = "\nReply with exactly OK."
                    prompt = (
                        tok.decode(
                            ids[
                                : 1748
                                - len(tok.encode(end, add_special_tokens=False).ids)
                            ]
                        )
                        + end
                    )
                    prompt = (
                        "A "
                        * (1750 - len(tok.encode(prompt, add_special_tokens=False).ids))
                        + prompt
                    )
                    msgs = [{"role": "user", "content": prompt}]
                    for key in ("cold", "repeat"):
                        answer = sample(model, key, msgs, muse, out)
                    msgs.extend(
                        [
                            {"role": "assistant", "content": answer},
                            {"role": "user", "content": "Reply with exactly YES."},
                        ]
                    )
                    sample(model, "followup", msgs, muse, out)
                for key, raw in images.items():
                    data = "data:image/png;base64," + base64.b64encode(raw).decode()
                    msgs = [
                        {
                            "role": "user",
                            "content": [
                                {"type": "image_url", "image_url": {"url": data}},
                                {
                                    "type": "text",
                                    "text": "Which application is shown in this icon? Reply in one word.",
                                },
                            ],
                        }
                    ]
                    if args.long_images:
                        part = msgs[0]["content"][1]
                        part["text"] = (
                            "Ignore the following log and answer the question after it.\n"
                            + "".join(
                                f"Item {i} completed without errors.\n"
                                for i in range(160)
                            )
                            + part["text"]
                        )
                    for suffix in ("", "-repeat"):
                        sample(model, key + suffix, msgs, muse, out)
                if not muse:
                    b.write(out / "cache.json", call("/health"))
            meta["phases"]["vision"] = "complete"
        except BaseException:
            meta["phases"]["vision"] = "failed"
            raise
        finally:
            b.write(root / "run.json", meta)


if __name__ == "__main__":
    main()
