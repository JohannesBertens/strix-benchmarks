"""Feed exact teacher-forced prefixes to Loom's single-row capture API."""

import os
from pathlib import Path

from loom.bench import capture, kld_ref


def dump(work, docs):
    src = Path(
        os.getenv(
            "LOOM_MODEL", Path(os.environ["MODELS"]) / "ciruai/Qwen4-35B-A3B-Ciru-CROWN"
        )
    ).resolve()
    if (
        kld_ref.load_tokenizer(src / "tokenizer.json").get_vocab()
        != kld_ref.load_tokenizer().get_vocab()
    ):
        raise ValueError("incompatible tokenizer")
    ids = work / "ids.txt"
    lengths = []
    with ids.open("x") as stream:
        for doc in docs:
            for pos in doc["positions"]:
                print(len(lengths), pos, *doc["ids"][:pos], file=stream)
                lengths.append(pos)
    log = capture(
        src, work, ids, os.environ["PRESET"], os.environ["MODE"], Path(".cache/capture")
    )
    traces = [
        line.split() for line in log.read_text().splitlines() if line[:1].isdigit()
    ]
    if [(int(t[0]), int(t[1])) for t in traces] != list(enumerate(lengths)):
        raise ValueError("incomplete or misaligned Loom capture")
