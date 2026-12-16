"""Verify the native teacher-forced spool before projecting Qwen4 logits."""

import struct
import subprocess
from pathlib import Path

from common.benchmark import write
from fixtures import sha
from score import VOCAB


def unpack(src, dest, ids):
    with src.open("rb") as f, dest.open("xb") as out:

        def expect(data):
            if f.read(len(data)) != data:
                raise ValueError(f"{src}: invalid framing or input mismatch")

        n = len(ids)
        expect(struct.pack("<8sQQQ", b"TMLLOG01", VOCAB, n - 1, n))
        expect(struct.pack(f"<{n}I", *ids))
        for pos, token in enumerate(ids[:-1]):
            expect(struct.pack("<IQ", token, pos))
            data = f.read(4 * VOCAB)
            if len(data) != 4 * VOCAB:
                raise ValueError(f"{src}: short logit row")
            out.write(data)
        expect(struct.pack("<8sQ", b"TMLEOF01", n - 1))
        if f.read(1):
            raise ValueError(f"{src}: trailing data")


def dump(work, docs):
    root = Path(".cache/strix-lab")
    binary = root / "build/strix-hip-decode-token"
    model = root / "qwen4-35b-a3b-q4_k.gguf"
    args = [
        "--teacher-forced-score=prompt",
        "--generate",
        "1",
        "--context",
        "262144",
        "--no-mtp",
    ]
    write(
        work / "capture.json",
        {"model": sha(model), "binary": sha(binary), "args": args},
    )
    with (work / "tool.log").open("x") as log:
        for doc in docs:
            w = doc["w"]
            ids = doc["ids"]
            path = work / f"window-{w}.txt"
            spool = work / f"window-{w}.spool"
            path.write_text(" ".join(map(str, ids)) + "\n")
            subprocess.run(
                [
                    binary,
                    model,
                    "--prompt-ids",
                    path,
                    *args,
                    "--teacher-logits-file",
                    spool,
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )
            unpack(spool, work / f"window-{w}.bin", ids)
            write(work / f"window-{w}.ids.json", ids)
            spool.unlink()
