"""Inspect the actual GGUF types in both target shards, excluding MTP and vision."""
import os
from collections import Counter
from pathlib import Path

from gguf import GGUFReader

base = Path(os.environ.get("MODELS", Path.home() / "models"))
files = sorted((base / "nemochonk/loom-q4/parameter/UD-Q4_K_XL").glob("*.gguf"))
if len(files) != 2:
    raise ValueError(files)
counts = Counter(t.tensor_type.name for f in files for t in GGUFReader(f).tensors)
print(dict(counts))
if counts != {"F32": 598, "Q8_0": 394, "MXFP4": 56}:
    raise ValueError("unexpected GGUF tensor types")
