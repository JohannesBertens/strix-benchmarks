"""Reconstruct complete WikiText windows, tokenize once, then select held-out IDs."""

import hashlib
import json
from pathlib import Path

from tokenizers import Tokenizer

V2 = Path("data/quality-v2.jsonl")
TOKENIZER = Path("data/tokenizer.json")
V1 = Path("data/quality.jsonl")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inputs(path):
    expected = {
        Path(name): digest
        for digest, name in (
            line.split(maxsplit=1)
            for line in Path("data/SHA256SUMS").read_text().splitlines()
        )
    }
    for item in (TOKENIZER, path):
        if sha(item) != expected[item]:
            raise ValueError(f"input mismatch: {item}")
    with path.open() as f:
        return list(map(json.loads, f))


def build():
    tok = Tokenizer.from_file(str(TOKENIZER))
    windows = {}
    for r in inputs(V1):
        text = r["prompt"] + r["actual"]
        if windows.setdefault(r["w"], text) != text:
            raise ValueError("inconsistent source window")
    for w, text in sorted(windows.items()):
        ids = tok.encode(text, add_special_tokens=False).ids
        if len(ids) < 768:
            raise ValueError("window too short")
        positions = [256 + i * (len(ids) - 257) // 511 for i in range(512)]
        yield {"w": w, "ids": ids, "positions": positions}


if __name__ == "__main__":
    for doc in build():
        print(json.dumps(doc, separators=(",", ":")))
