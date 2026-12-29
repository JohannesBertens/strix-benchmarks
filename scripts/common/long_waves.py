"""Generate exact-length raw continuations from the four wave source excerpts."""

import json
from hashlib import sha256
from pathlib import Path

INPUT = 32768
OUTPUT = 2048
SIZES = {"32k": (INPUT, OUTPUT), "control": (3182, 512)}


def prompt(key, text):
    return f"Run {key}.\n" + text


def prompts(profile="32k", tokenizer_path="data/tokenizer.json", *, added_tokens=0):
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    fixtures = json.loads(Path("data/waves/prompts.json").read_text())
    result = []
    for i, fixture in enumerate(fixtures):
        kind = "code" if i % 2 else "prose"
        source = Path(f"data/speed/{kind}_128k.txt").read_text()
        start = source.index(fixture["content"][:3000])
        text = prompt("A0", source[start:])
        encoded = tokenizer.encode(text, add_special_tokens=False)
        excerpt = text[: encoded.offsets[INPUT - 1][1]]
        if (
            tokenizer.encode(excerpt, add_special_tokens=False).ids
            != encoded.ids[:INPUT]
        ):
            raise ValueError(f"Unstable token boundary for fixture {i}")
        if profile == "control" or added_tokens:
            # Keep the continuation point identical. Trim only the start of the source.
            prefix = len(
                tokenizer.encode(prompt("A0", ""), add_special_tokens=False).ids
            )
            pos = INPUT - SIZES[profile][0] + prefix + added_tokens
            result.append(excerpt[encoded.offsets[pos][0] :])
        else:
            result.append(excerpt.removeprefix(prompt("A0", "")))
    return result


def hashes(profile="32k", tokenizer_path="data/tokenizer.json", *, added_tokens=0):
    from run import WAVES
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    fixtures = prompts(profile, tokenizer_path, added_tokens=added_tokens)
    result = {}
    for wave in "ABCDEFG":
        for lane in WAVES[wave]:
            key = wave + str(lane)
            text = prompt(key, fixtures[lane % 4])
            if (
                len(tokenizer.encode(text, add_special_tokens=False).ids)
                != SIZES[profile][0] - added_tokens
            ):
                raise ValueError(f"{key} has the wrong length")
            result[key] = sha256(text.encode()).hexdigest()
    return result
