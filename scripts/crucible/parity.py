"""Compare paired cold Qwen4 speed captures using the fixed project tokenizer."""

import json
import sys
from pathlib import Path

from tokenizers import Tokenizer


def read(root, mode):
    meta = json.loads((root / "run.json").read_text())
    if (meta["engine"], meta["mode"], meta["phases"]["speed"]) != (
        "crucible",
        mode,
        "complete",
    ):
        raise ValueError(f"Incorrect capture {root}")
    rows = {}
    for line in (root / "speed/speed.jsonl").read_text().splitlines():
        row = json.loads(line)
        key = row["case"], row["repeat"]
        if row["cached"] != 0 or row["output_tokens"] != 128 or key in rows:
            raise ValueError(f"Invalid cold sample {key}")
        rows[key] = row
    return meta, rows


def main(control, draft):
    a, left = read(control, "ar")
    b, right = read(draft, "dflash2")
    if any(
        a.get(k) != b.get(k)
        for k in ("engine", "model", "version", "options", "speed_protocol")
    ):
        raise ValueError("Mismatched configurations")
    if not left or left.keys() != right.keys():
        raise ValueError("Mismatched cases")
    tok = Tokenizer.from_file("data/tokenizer.json")
    for key, row in left.items():
        other = right[key]
        if row["input_tokens"] != other["input_tokens"]:
            raise ValueError(f"Different prompt sizes for {key}")
        x, y = [
            tok.encode(r["text"], add_special_tokens=False).ids for r in (row, other)
        ]
        prefix = next(
            (i for i, pair in enumerate(zip(x, y)) if pair[0] != pair[1]),
            min(len(x), len(y)),
        )
        print(
            json.dumps(
                {
                    "case": key[0],
                    "repeat": key[1],
                    "exact": row["text"] == other["text"],
                    "retokenized_lengths": [len(x), len(y)],
                    "common_prefix": prefix,
                }
            )
        )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
