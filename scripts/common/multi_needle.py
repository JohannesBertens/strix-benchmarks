"""Reproducible three-key retrieval with a fixed token budget and seed."""

import hashlib
import random
import re

DEPTHS = (10, 50, 90)
LABELS = ("amber", "indigo", "silver")


def build(tokenizer, size, seed=0):
    if size not in (256, 512, 1024):
        raise ValueError("use a 256, 512 or 1024 Ki-token context")
    budget = size * 1024 - 1024
    rng = random.Random(f"{size}-{seed}")
    codes = [f"{n:08d}" for n in rng.sample(range(10000000, 100000000), 3)]
    order = [1, 2, 0]
    filler = " A botanist walked along the old canal at sunrise, mapping the reeds, weathered bridges and narrow footpaths."

    def ids(s):
        return tokenizer.encode(s, add_special_tokens=False).ids

    unit = ids(filler)
    parts = [ids(f"{size}K archive {seed}. Read all three records.\n")]
    ends = []
    used = len(parts[0])
    for depth, label, code in zip(DEPTHS, LABELS, codes, strict=True):
        n = budget * depth // 100 - used
        padding = (unit * (n // len(unit) + 1))[:n]
        record = ids(f"\nThe {label} archive code is {code}.\n")
        parts.extend([padding, record])
        ends.append(used + n)
        used += n + len(record)
    question = ids(
        "\nReturn the indigo, silver and amber archive codes in that order. Write only the three eight-digit numbers separated by single spaces.\nAnswer:"
    )
    n = budget - used - len(question)
    parts.extend([(unit * (n // len(unit) + 1))[:n], question])
    tokens = [t for part in parts for t in part]
    text = tokenizer.decode(tokens, skip_special_tokens=False)
    actual = tokenizer.encode(text, add_special_tokens=False)
    positions = [actual.char_to_token(text.index(code)) for code in codes]
    if (
        abs(len(actual.ids) - budget) > 32
        or any(text.count(c) != 1 for c in codes)
        or any(
            p is None or abs(p - e) > 32 for p, e in zip(positions, ends, strict=True)
        )
    ):
        raise ValueError("unexpected multi-needle tokenization")
    return text, {
        "seed": seed,
        "context": size * 1024,
        "tokens": len(actual.ids),
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "codes": dict(zip(LABELS, codes, strict=True)),
        "positions": positions,
        "key": " ".join(codes[i] for i in order),
    }


def assess(meta, answer):
    result = {"found": meta["key"] in answer, "exact": meta["key"] == answer.strip()}
    if "codes" in meta:
        observed = re.findall(r"(?<!\d)\d{8}(?!\d)", answer)
        matches = {label: code in observed for label, code in meta["codes"].items()}
        result.update(
            found=all(matches.values()),
            per_key=matches,
            ordered=observed == meta["key"].split(),
        )
    return result
