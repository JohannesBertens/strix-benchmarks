"""Rebuild Nano's fixed WikiText windows from the Qwen source text."""

import hashlib
import json
import sys
from pathlib import Path

from mistral_common.tokens.tokenizers.tekken import Tekkenizer
from tokenizers import Tokenizer

root = Path(sys.argv[1])
tekken = root / "source/tekken.json"
for path in [tekken, root / "faf/tekken.json"]:
    if (
        hashlib.sha256(path.read_bytes()).hexdigest()
        != "27aeaa4a09f008272de4fb4636d39e11822ac0fe6b6c7431344a191d8f1bb70c"
    ):
        raise ValueError(path)
tok = Tekkenizer.from_file(str(tekken))
others = [
    Tokenizer.from_file(str(root / p / "tokenizer.json"))
    for p in ("loom-q8", "loom-q4")
]
windows = {}
for r in map(json.loads, Path("data/quality.jsonl").read_text().splitlines()):
    text = r["prompt"] + r["actual"]
    if windows.setdefault(r["w"], text) != text:
        raise ValueError("inconsistent window")
for w in range(20):
    text = windows[w]
    ids = tok.encode(text, bos=False, eos=False)
    if len(ids) < 768 or any(
        t.decode(ids, skip_special_tokens=False) != text for t in others
    ):
        raise ValueError(w)
    positions = [256 + i * (len(ids) - 257) // 511 for i in range(512)]
    print(json.dumps({"w": w, "ids": ids, "positions": positions}))
