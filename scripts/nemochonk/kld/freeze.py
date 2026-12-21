"""Record a native teacher only after all fresh-process controls completed."""

import gzip
import io
import json
import os
import sys
from pathlib import Path

from score import DIGEST, digest, score, windows

ref, dest = map(Path, sys.argv[1:])
root = Path(os.environ.get("MODELS", Path.home() / "models")) / "nemochonk"
lock = root / "loom-q8/source.lock.json"
if digest(lock) != "b14a4ea3d272ef18fe134eb9c5860170b42b926c64165336466a83ce9cb4a3f1":
    raise ValueError("unexpected source metadata")
teacher = ref / "teacher"
dest.mkdir(parents=True, exist_ok=True)
manifest = {
    "model": "mistralai/NemoChonk-Nano-95B-A7B-Preview",
    "revision": "9cd610c3f4de49ebdaed5ca745acee74757713d6",
    "llama_cpp": "71cc0a444e7dd81c600c660a3a863158bc7e2ddf",
    "precision": "BF16 dense, FP32 exceptions, native MXFP4 experts, F32 KV, flash attention disabled",
    "vocab": 262144,
    "source": json.loads(lock.read_text())["files"],
    "tokenizer_sha256": digest(root / "source/tekken.json"),
    "params_sha256": digest(root / "source/params.json"),
    "gguf_sha256": digest(root / "native.gguf"),
    "fixture_sha256": DIGEST,
    "protocol": "nano-native-v2",
    "windows": [digest(teacher / f"{r['w']}.bin") for r in windows()],
}
for label in ("teacher", "repeat", "chunk", "batch"):
    if not (ref / label / "done").exists():
        raise ValueError(f"{label} incomplete")
selected = dest / "top200.jsonl.gz"
with (
    gzip.GzipFile(str(selected), mode="xb", compresslevel=2, mtime=0) as f,
    io.TextIOWrapper(f) as text,
):
    repeat = score(teacher, ref / "repeat", dest / "repeat.json", text)
manifest["selected_sha256"] = digest(selected)
if repeat["confident_flips"] or repeat["full_kl"] > 1e-5:
    raise ValueError("unstable fresh-process repeat")
for label in ("chunk", "batch"):
    score(teacher, ref / label, dest / f"{label}.json")
(dest / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
