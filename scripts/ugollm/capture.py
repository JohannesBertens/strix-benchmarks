"""Replay observed IDs serially through the native tinygrad logits session."""

import sys
from pathlib import Path

import numpy as np
from ugollm.qwen4.tg.session import Qwen4Session

model, root = sys.argv[1:]
session = Qwen4Session(model, 4096, rows=1, chunk=32, logits=True, speculative=0)
for line in (Path(root) / "windows.txt").read_text().splitlines():
    w, *ids = map(int, line.split())
    session.reset()
    with (Path(root) / f"window-{w}.bin").open("xb") as out:
        for token in ids[:-1]:
            logits = np.asarray(session.step([token]), dtype="<f4")
            if logits.shape != (1, 248320):
                raise ValueError(f"unexpected vocabulary shape {logits.shape}")
            logits.tofile(out)
