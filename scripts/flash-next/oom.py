"""Preserve non-sensitive evidence of a Loom memory guard stop during C8."""

import json
import re
from pathlib import Path


def confirmed(folder):
    archive = folder / "waves/oom.json"
    if not archive.exists():
        return None
    info = json.loads(archive.read_text())
    if not (
        info["source"] == "memguard"
        and info["concurrency"] == 8
        and info["status"] == "OOM"
        and 0 <= info["usable_mib"] < info["hard_limit_mib"]
    ):
        raise ValueError(f"Invalid memory evidence: {archive}")
    return info


def capture(folder):
    from benchmark import rows
    from scores import score_records

    out = folder / "waves"
    meta = json.loads((folder / "run.json").read_text())
    if meta["engine"] != "ds-loom" or meta["phases"].get("waves") != "failed":
        return
    guard = out / "memguard.log"
    if not guard.exists() or not (out / "waves.jsonl").exists():
        return
    log = guard.read_text()
    watch = re.search(r"memguard: watching pid (\d+), .*?hard ([\d.]+) GiB", log)
    kill = re.search(r"memguard: KILLED pid (\d+), usable (\d+) MiB", log)
    if not watch or not kill or watch[1] != kill[1]:
        return
    limit = float(watch[2]) * 1024
    usable = int(kill[2])
    if usable >= limit or f"(pid {kill[1]}," not in (out / "server.log").read_text():
        return
    waves = rows(out / "waves.jsonl")
    if [w["wave"] for w in waves] != list("ABCDEFG"):
        return
    last = waves[-1]
    if last["concurrency"] != 8 or not any("error" in r for r in last["requests"]):
        return
    scores = list(score_records(waves[:-1], out))
    info = dict(
        source="memguard",
        status="OOM",
        concurrency=8,
        usable_mib=usable,
        hard_limit_mib=limit,
    )
    for name, text in [
        ("scores.jsonl", "".join(json.dumps(s) + "\n" for s in scores)),
        ("oom.json", json.dumps(info, indent=2) + "\n"),
    ]:
        path = out / name
        if not path.exists():
            with path.open("x") as stream:
                stream.write(text)
        elif path.read_text() != text:
            raise ValueError(f"Evidence conflict: {path}")


if __name__ == "__main__":
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
    for name in sys.argv[1:]:
        capture(Path(name))
