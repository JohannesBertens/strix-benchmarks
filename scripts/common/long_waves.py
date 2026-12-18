"""Extend the four short fixtures with the same source text to 32,768 tokens."""

import json
from pathlib import Path

INPUT = 32768
OUTPUT = 2048


def prompts():
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file("data/tokenizer.json")
    fixtures = json.loads(Path("data/waves/prompts.json").read_text())
    result = []
    for i, fixture in enumerate(fixtures):
        code = i % 2
        kind = "code" if code else "prose"
        source = Path(f"data/speed/{kind}_128k.txt").read_text()
        start = source.index(fixture["content"][:3000])
        if code:
            task = (
                "Write a C++20 reference implementation of 30 different production-ready infrastructure "
                "modules with independent unit tests, based on the code above. Implement in order: "
                "bounded ring buffer, slab allocator, thread pool, write-ahead log, retry scheduler, "
                "then 25 more distinct modules. For EACH module provide a complete standalone header "
                "with error handling, documentation, and at least ten runnable tests including edge "
                "cases. No stubs or omissions. Output all 30 modules in one answer."
            )
            opening = (
                "\n\n## Module 1 of 30: Bounded ring buffer\n\n```cpp\n#pragma once\n"
            )
        else:
            task = (
                "Write a detailed engineering review of the field notes. Analyze the first 50 cases "
                "individually in order. For each case give at least 300 words covering observations, "
                "failure modes, operational trade-offs, a concrete fault injection test and rollback "
                "criteria. Write all 50 full reviews in one response. Do not combine cases."
            )
            opening = "\n\n## Review 1 of 50\n\n### Observations\n"
        prefix = "<|im_start|>user\nRun A0.\n"
        suffix = (
            "\n\n"
            + task
            + "<|im_end|>\n<|im_start|>assistant\n<think></think>"
            + opening
        )
        text = source[start:]
        encoded = tokenizer.encode(text, add_special_tokens=False)
        n = INPUT - len(tokenizer.encode(prefix + suffix, add_special_tokens=False).ids)
        offsets = encoded.offsets
        for marker in ("", "---\n\n", "Task:\n", "Your task:\n"):
            for size in range(n - 5, n + 2):
                content = (
                    text[: offsets[size - 1][1]].rstrip()
                    + "\n\n"
                    + marker
                    + suffix.lstrip()
                )
                if (
                    len(
                        tokenizer.encode(prefix + content, add_special_tokens=False).ids
                    )
                    == INPUT
                ):
                    result.append(content)
                    break
            else:
                continue
            break
        else:
            raise ValueError(f"No exact input length for fixture {i}")
    return result


def hashes():
    from hashlib import sha256

    from run import WAVES
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file("data/tokenizer.json")
    fixtures = prompts()
    result = {}
    for wave in "ABCDEFG":
        for lane in WAVES[wave]:
            key = wave + str(lane)
            text = f"<|im_start|>user\nRun {key}.\n" + fixtures[lane % 4]
            if len(tokenizer.encode(text, add_special_tokens=False).ids) != INPUT:
                raise ValueError(f"{key} has the wrong length")
            result[key] = sha256(text.encode()).hexdigest()
    return result
