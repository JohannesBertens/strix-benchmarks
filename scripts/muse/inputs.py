"""Rebuild fixed Muse inputs with the original 1.5 tokenizer."""

import hashlib
import json
import sys
from pathlib import Path

from tokenizers import Tokenizer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from nano import message

DATA = Path("data/muse-glimmer-1.5")
tokfile = Path(sys.argv[1]) / "tokenizer.json"
if (
    hashlib.sha256(tokfile.read_bytes()).hexdigest()
    != "c9dbee66967b58f31a7c27f723c3760da3526ccd0427578e8905b0abb0031c4d"
):
    raise ValueError("unexpected Muse tokenizer")
tok = Tokenizer.from_file(str(tokfile))


def encode(text):
    return tok.encode(text, add_special_tokens=False).ids


windows = {}
for r in map(json.loads, Path("data/quality.jsonl").read_text().splitlines()):
    text = r["prompt"] + r["actual"]
    if windows.setdefault(r["w"], text) != text:
        raise ValueError("inconsistent window")
with (DATA / "quality-v2.jsonl").open("x") as f:
    for w in range(20):
        ids = encode(windows[w])
        if len(ids) < 768:
            raise ValueError(w)
        pos = [256 + i * (len(ids) - 257) // 511 for i in range(512)]
        print(json.dumps({"w": w, "ids": ids, "positions": pos}), file=f)
speed = {}
for path in sorted(Path("data/speed").glob("*.txt")):
    text = message(path.read_text())
    count = len(encode(text))
    if count > 261888:
        raise ValueError(count)
    speed[path.stem] = {
        "tokens": count,
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
    }
with (DATA / "speed.json").open("x") as f:
    print(json.dumps(speed, indent=2), file=f)
