"""Fixed repository tasks and token-aligned context scaling continuations."""

import ast
import json
from pathlib import Path

from long_waves import prompt, prompts

TASKS = json.loads(Path("data/engineering.json").read_text())
SIZES = (4, 16, 32, 64, 128, 256)


def coding(index):
    task = TASKS[index]
    return (
        "<|im_start|>user\nYou are reviewing a Python benchmark repository. "
        "Respond with a single JSON object and no Markdown.\n\n"
        + task["source"]
        + "\n\n"
        + task["request"]
        + "<|im_end|>\n<|im_start|>assistant\n<think></think>"
    )


def grade(index, text):
    task = TASKS[index]
    expected = task["answer"]
    try:
        actual = json.loads(text)
        if task["kind"] != "edit":
            return actual == expected
        if not isinstance(actual, dict) or set(actual) != {"line"}:
            return False

        def tree(line):
            line = line.strip()
            if not line.startswith("return "):
                line = "metrics(" + line + ")"
            return ast.dump(ast.parse(line))

        return tree(actual["line"]) in {tree(line) for line in expected.values()}
    except (ValueError, SyntaxError, AttributeError, RecursionError):
        return False


def scaling(tokenizer, lanes, sizes=SIZES):
    """Expand leftwards from the exact endpoints of the 32K workload."""
    fixtures = prompts()
    batches = {size: [] for size in sizes}
    for i, excerpt in enumerate(fixtures):
        if i >= lanes:
            break
        kind = "code" if i % 2 else "prose"
        source = Path(f"data/speed/{kind}_128k.txt").read_text()
        source = source.split("<|im_start|>user\n", 1)[1].split("<|im_end|>", 1)[0]
        source = source[: source.rfind("\n\n")]
        start = source.index(excerpt[:3000])
        history = (source + "\n\n") * 3 + source[:start] + excerpt

        def encode(t):
            return tokenizer.encode(t, add_special_tokens=False)

        offsets = encode(history).offsets
        for size in sizes:
            count = size * 1024
            if size == 32:
                batches[size].extend(
                    (lane, prompt(f"G{lane}", excerpt)) for lane in range(i, lanes, 4)
                )
                continue
            for sep in (".\n", ".\n\n", ":\n", ". Begin.\n"):
                prefix = "Run G0" + sep
                pos = len(offsets) - count + len(encode(prefix).ids)
                suffix = history[offsets[pos][0] :]
                if len(encode(prefix + suffix).ids) == count:
                    break
            else:
                raise ValueError(f"No stable boundary for {size}K fixture {i}")
            for lane in range(i, lanes, 4):
                value = f"Run G{lane}" + sep + suffix
                batches[size].append((lane, value))
    return {size: [s for _, s in sorted(batch)] for size, batch in batches.items()}
