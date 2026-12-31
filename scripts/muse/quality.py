"""Use the Qwen v2 partition and scorer with Muse-specific IDs and reference."""

import gzip
import json
import os
import shutil
import subprocess as sp
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reference"))
from fixtures import sha
from score import read, score
from selected import project

DATA = Path("data/muse-glimmer-1.5")
FIXTURE = DATA / "quality-v2.jsonl"
DIGEST = "18d5e7718a547583fc878c89bb81420e2df34cd8494846a17399ebe18312425e"
VOCAB = 202048
if sha(FIXTURE) != DIGEST:
    raise ValueError("unexpected Muse fixture")
docs = list(map(json.loads, FIXTURE.read_text().splitlines()))
teacher = DATA / "bf16-v2/top200.jsonl.gz"


def load(path, reference=False):
    data = read(path, docs, reference, fixture=DIGEST)
    if len(data) != 10240 or any(
        max(r["ids"] + [r["top1"]]) >= VOCAB for r in data.values()
    ):
        raise ValueError("invalid Muse vocabulary or coverage")
    return data


def write(path, data):
    with path.open("x") as f:
        print(json.dumps(data, indent=2, allow_nan=False), file=f)


def freeze():
    root = Path(".cache/muse15/reference")
    raw = root / "teacher/top200.jsonl.gz"
    t = load(raw, True)
    manifest = json.loads((raw.parent / "capture.json").read_text())
    if manifest["sha256"] != sha(raw):
        raise ValueError(raw)
    for control in ("repeat", "chunk", "batch"):
        path = root / control / "top200.jsonl.gz"
        config = json.loads((path.parent / "capture.json").read_text())
        if config["sha256"] != sha(path):
            raise ValueError(path)
        # Re-project the full logits on the primary IDs during capture.
        manifest[control] = {"capture": config, "scores": score(t, load(path))}
    if (
        manifest["repeat"]["scores"]["mean"] > 1e-5
        or manifest["repeat"]["scores"]["decided_flips"]
    ):
        raise ValueError("unstable repeat")
    teacher.parent.mkdir()
    shutil.copyfile(raw, teacher)
    write(teacher.parent / "manifest.json", manifest)


def capture(engine, out):
    base = Path(os.environ["MODELS"]) / "muse-glimmer-1.5/loom"
    params = base / "parameter"
    binary = Path(".cache/muse15", engine).resolve()
    if engine == "libosmos" and os.getenv("MUSE_OSMOS_VERSION") == "0.39.1":
        suffix = "-sdk" if os.getenv("MUSE_SDK", "1") == "1" else ""
        binary = binary.with_name("libosmos-0391" + suffix)
    work = out / "work"
    work.mkdir()
    loom = engine == "loom"
    lines = []
    if loom:
        from prepare import prepare

        pkg = out / "package"
        prepare(base, pkg, 1, container=True)
        card = json.loads((pkg / "model.json").read_text())
        card["presets"]["chat"]["execution"].update(
            draft_depth=0, context_capacity=32768, prefill_capacity=2048
        )
        (pkg / "model.json").write_text(json.dumps(card, indent=2))
        cmd = ["scripts/loom/run.sh", binary, pkg, params, work, "chat", str(VOCAB)]
    else:
        cmd = [binary, os.environ["MUSE_TARGET"], work]
        if engine != "libosmos":
            cmd.append("--positions")
    for d in docs:
        ids, p = d["ids"], d["positions"]
        fields = (
            [d["w"], len(ids), len(p), *ids, *p]
            if loom
            else [d["w"], len(ids), *ids, len(p), *p]
        )
        lines.append(" ".join(map(str, fields)))
    with (out / "capture.log").open("x") as log:
        sp.run(
            cmd,
            input="\n".join(lines) + "\n",
            text=True,
            stdout=log,
            stderr=sp.STDOUT,
            check=True,
        )
    return work


def student(engine, out, raw=None):
    manifest = json.loads((teacher.parent / "manifest.json").read_text())
    if sha(teacher) != manifest["sha256"]:
        raise ValueError(teacher)
    t = load(teacher, True)
    work = raw if raw is not None else capture(engine, out)
    target = out / "selected.jsonl.gz"
    hashes = []
    torch.set_num_threads(4)
    with gzip.GzipFile(str(target), "xb", mtime=0, compresslevel=2) as f:
        for d in docs:
            w = d["w"]
            loom = engine == "loom"
            path = work / (f"{w}.bin" if loom else f"window-{w}.bin")
            count = 512
            if path.stat().st_size != count * VOCAB * 4:
                raise ValueError(path)
            hashes.append(sha(path))
            rows = np.memmap(path, mode="c", dtype="<f4", shape=(count, VOCAB))
            for i, pos in enumerate(d["positions"]):
                lp = torch.from_numpy(rows[i]).double().log_softmax(-1)
                row = project(d, pos, lp, DIGEST, t[w, pos], vocab=VOCAB)
                f.write((json.dumps(row, separators=(",", ":")) + "\n").encode())
    result = score(t, load(target))
    result.update(
        protocol="v2",
        reference=manifest["sha256"],
        fixture=DIGEST,
        raw_sha256=hashes,
        selected_sha256=sha(target),
    )
    write(out / "scores.json", result)
    print(engine, result["mean"], result["top1"], flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        freeze()
    else:
        student(sys.argv[1], Path(sys.argv[2]))
