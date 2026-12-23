"""One independent ROCm Transformers process per Muse 1.5 control."""

import gzip
import json
import sys
from pathlib import Path

import torch
import transformers
from fixtures import sha
from generate import forward
from selected import project

fixture = Path("data/muse-glimmer-1.5/quality-v2.jsonl")
digest = sha(fixture)
if digest != "18d5e7718a547583fc878c89bb81420e2df34cd8494846a17399ebe18312425e":
    raise ValueError(fixture)
label = sys.argv[1]
batch, chunk = {
    "teacher": (1, None),
    "repeat": (1, None),
    "chunk": (1, 128),
    "batch": (2, None),
}[label]
root = Path("/evidence") / label
root.mkdir()
model, info = transformers.MuseGlimmerForConditionalGeneration.from_pretrained(
    "/model",
    dtype=torch.bfloat16,
    device_map="cuda:0",
    local_files_only=True,
    use_kernels=False,
    attn_implementation="eager",
    output_loading_info=True,
)
if any(
    info.get(k)
    for k in ("missing_keys", "mismatched_keys", "unexpected_keys", "error_msgs")
):
    raise ValueError(str(info)[:800])
model.eval()
if label == "teacher":
    teacher = {}
else:
    from score import read

    teacher = read(
        Path("/evidence/teacher/top200.jsonl.gz"),
        list(map(json.loads, fixture.read_text().splitlines())),
        True,
        fixture=digest,
    )
with (
    torch.inference_mode(),
    gzip.GzipFile(str(root / "top200.jsonl.gz"), "xb", mtime=0, compresslevel=2) as f,
):
    for doc in map(json.loads, fixture.read_text().splitlines()):
        for pos, lp in forward(model, doc["ids"], doc["positions"], batch, chunk):
            row = project(
                doc, pos, lp, digest, teacher.get((doc["w"], pos)), vocab=202048
            )
            f.write((json.dumps(row, separators=(",", ":")) + "\n").encode())
        print(label, doc["w"], flush=True)
(root / "capture.json").write_text(
    json.dumps(
        {
            "model": "meta-models/Muse-Glimmer-1.5-30B",
            "revision": "4bc2b4050e6e7ea0d989131dbe55d7eb5b1a72aa",
            "batch": batch,
            "chunk": chunk,
            "attention": "eager",
            "dtype": "bf16",
            "fixture": digest,
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "hip": torch.version.hip,
            "sha256": sha(root / "top200.jsonl.gz"),
        },
        indent=2,
    )
    + "\n"
)
