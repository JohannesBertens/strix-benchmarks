"""Combine matched native conversation runs and target-only KLD v2 evidence."""

import hashlib
import json
import sys
from pathlib import Path

from latency_report import ROOT, agents


def read(path):
    return json.loads(path.read_text())


def report(folder):
    profiles = []
    baseline = reference = None
    for run, quality in read(folder / "runs.json"):
        path = ROOT / "results" / run
        meta = read(path / "run.json")
        engine = meta["engine"]
        res = read(path / "agents/turns.json")["res"]
        if meta["phases"]["agents"] != "complete" or meta["mode"] != "mtp":
            raise ValueError(run)
        if engine == "halogen" and res.get("eos") != [1]:
            raise ValueError("expected agent_bench stop ID 1")
        stats, _ = agents(path / "agents")
        plan = {(t["agent"], t["turn"]): t["new"] for t in res["turns"]}
        if baseline is None:
            baseline = plan
        if plan != baseline or sum(plan.values()) != 98757:
            raise ValueError("mismatched prompt lengths")
        profile = {
            "engine": engine,
            "version": meta["version"],
            "run": run,
            "agents": stats,
        }
        profiles.append(profile)
        if not quality:
            continue
        path = ROOT / "results" / quality
        other = read(path / "run.json")
        scores = read(path / "kld/scores.json")
        coverage = read(path / "kld/coverage.json")[engine]
        score = scores["scores"][engine]
        identity = (scores["teacher"], scores["fixture"])
        if reference is None:
            reference = identity
        if (
            other["version"] != meta["version"]
            or other["engine"] != engine
            or other["kld_version"] != "v2"
            or other["phases"]["kld"] != "complete"
            or scores["capture"]["mode"] != "ar"
            or identity != reference
            or score["windows"] != 20
            or score["positions"] != 10240
            or coverage["errors"]
            or any(
                coverage[key] != 10240
                for key in ("expected", "observed", "usable", "matched", "reference")
            )
            or hashlib.sha256((path / "kld/raw.jsonl").read_bytes()).hexdigest()
            != scores["capture"]["student_sha256"]
        ):
            raise ValueError(quality)
        profile["quality"] = dict(
            run=quality,
            **{k: score[k] for k in ("mean", "top1", "positions", "windows")},
        )
    (folder / "agents.json").write_text(json.dumps(profiles, indent=2) + "\n")


if __name__ == "__main__":
    report(Path(sys.argv[1]))
