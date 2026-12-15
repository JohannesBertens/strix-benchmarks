"""Check the frozen v2 teacher without PyTorch or an accelerator."""

import json
from pathlib import Path

from fixtures import TOKENIZER, V2, build, inputs, sha
from score import capture_digest, read


def verify():
    docs = inputs(V2)
    if list(build()) != docs or len(docs) != 20:
        raise ValueError("unexpected token-first fixture")
    root = Path("data/bf16-v2")
    path = root / "teacher.jsonl.gz"
    metadata = json.loads((root / "manifest.json").read_text())
    if (
        metadata["raw"] != capture_digest(path)
        or metadata["status"] != "complete"
        or metadata["tokenizer"] != sha(TOKENIZER)
        or metadata["fixture"] != sha(V2)
        or metadata["teacher"] is not None
        or metadata["checkpoint"]
        != json.loads(Path(__file__).with_name("checkpoint.json").read_text())
        or metadata["positions"] != 10240
        or len(read(path, docs, True)) != 10240
    ):
        raise ValueError("unexpected BF16 v2 teacher")
    print(
        "Verified 10,240 selected-ID BF16 distributions over 20 reconstructed windows."
    )


if __name__ == "__main__":
    verify()
