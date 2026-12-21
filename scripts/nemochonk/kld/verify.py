"""Audit the portable Nano reference without loading weights or raw logits."""

import gzip
import json
import math
from pathlib import Path

from score import DIGEST, digest, windows

root = Path("data/nemochonk/native-v2")
meta = json.loads((root / "manifest.json").read_text())
selected = root / "top200.jsonl.gz"
if meta["fixture_sha256"] != DIGEST or digest(selected) != meta["selected_sha256"]:
    raise ValueError("wrong fixture or selected reference")
nll = []
confident = 0
with gzip.open(selected, "rt") as f:
    for r in windows():
        for p in r["positions"]:
            item = json.loads(next(f))
            ids = item["ids"]
            lp = item["lp"]
            total = math.fsum(math.exp(v) for v in [*lp, item["tail"]])
            if (
                (item["w"], item["pos"]) != (r["w"], p)
                or len(set(ids)) != 200
                or len(ids) != 200
                or len(lp) != 200
                or min(ids) < 0
                or max(ids) >= 262144
                or sorted(lp, reverse=True) != lp
                or not math.isclose(total, 1, abs_tol=1e-12, rel_tol=0)
            ):
                raise ValueError((r["w"], p))
            target = r["ids"][p]
            if target in ids and item["target_lp"] != lp[ids.index(target)]:
                raise ValueError("wrong target")
            confident += lp[0] - lp[1] >= 2
            nll.append(-item["target_lp"])
    if f.read():
        raise ValueError("unexpected rows")
for control in ("repeat", "chunk", "batch"):
    report = json.loads((root / f"{control}.json").read_text())
    if (
        report["positions"] != len(nll)
        or report["confident"] != confident
        or not math.isclose(
            report["reference_ppl"], math.exp(math.fsum(nll) / len(nll))
        )
        or not math.isclose(
            report["full_kl"], math.fsum(x["full_kl"] for x in report["windows"]) / 20
        )
    ):
        raise ValueError(control)
print(
    "Verified",
    len(nll),
    "Nano reference positions and",
    confident,
    "confident predictions",
)
