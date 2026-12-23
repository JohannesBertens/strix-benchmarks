"""Rescore a complete raw capture in a fresh directory without modifying the original."""

import datetime
import json
import sys
from pathlib import Path

from driver import MODEL, weights
from quality import student, write

for path in map(Path, sys.argv[1:]):
    meta = json.loads((path / "run.json").read_text())
    engine = meta["engine"]
    if (
        path.resolve().parent != Path("results/muse-glimmer-1.5", engine).resolve()
        or meta["model"] != MODEL
        or meta["sha256"] != weights(engine)[1]
        or meta["revision"] != weights(engine)[3]
        or meta["phases"]["kld"] in ("running", "complete")
        or not (path / "kld/selected.jsonl.gz").exists()
    ):
        raise ValueError(path)
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S.%fZ")
    dest = path.parent / stamp
    out = dest / "kld"
    out.mkdir(parents=True)
    meta.pop("telemetry", None)
    meta["capture"] = path.name
    print(dest, flush=True)
    try:
        student(engine, out, path / "kld/work")
        meta["phases"] = {"kld": "complete"}
    except Exception as exc:
        meta["phases"] = {"kld": str(exc)}
        raise
    finally:
        write(dest / "run.json", meta)
