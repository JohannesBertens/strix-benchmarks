"""Model-specific text adapters and a small exact-answer screen for Nano."""

import hashlib
import json
import urllib.request
from pathlib import Path


def message(text):
    prefix = "<|im_start|>user\n"
    suffix = "<|im_end|>\n<|im_start|>assistant\n<think></think>"
    if not text.startswith(prefix) or not text.endswith(suffix):
        raise ValueError("unexpected speed prompt wrapper")
    return text[len(prefix) : -len(suffix)]


def tasks(base, model, out, options):
    fixtures = Path("data/nemochonk/tasks.json")
    cases = json.loads(fixtures.read_text())
    passed = 0
    with (out / "answers.jsonl").open("x") as log:
        for question, answer in cases:
            body = {
                "model": model,
                "temperature": 0,
                **options,
                "max_tokens": 1024,
                "messages": [
                    {
                        "role": "user",
                        "content": question
                        + "\nReturn only the answer, without formatting or explanation.",
                    }
                ],
            }
            req = urllib.request.Request(
                base + "/v1/chat/completions",
                json.dumps(body).encode(),
                {"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=600) as response:
                result = json.load(response)
            choice = result["choices"][0]
            text = choice["message"]["content"] or ""
            correct = choice["finish_reason"] == "stop" and text.strip() == answer
            passed += correct
            print(
                json.dumps(
                    {
                        "model": model,
                        "question": question,
                        "expected": answer,
                        "answer": text,
                        "correct": correct,
                        "finish": choice["finish_reason"],
                        "usage": result.get("usage"),
                    }
                ),
                file=log,
                flush=True,
            )
    (out / "summary.json").write_text(
        json.dumps(
            {
                "passed": passed,
                "total": len(cases),
                "sha256": hashlib.sha256(fixtures.read_bytes()).hexdigest(),
            },
            indent=2,
        )
        + "\n"
    )
