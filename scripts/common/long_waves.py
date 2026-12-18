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
        task = fixture["content"].rsplit("\n\n", 1)[1]
        task = task.replace("800 words", "5000 words").replace(
            "150 lines", "1000 lines"
        )
        prefix = "<|im_start|>user\nRun A0.\n"
        suffix = "\n\n" + task + "<|im_end|>\n<|im_start|>assistant\n<think></think>"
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
