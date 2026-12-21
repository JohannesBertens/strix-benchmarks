"""Rebuild HT4 speed, greedy agreement, concurrency and target quality together."""

import argparse
import hashlib
import json
from pathlib import Path

from benchmark import ROOT, rows
from greedy_check import compare
from latency_report import agents, waves
from long_waves import hashes
from matrix import assemble, load, require
from repeat_c8 import WORKLOADS, aggregate
from tokenizers import Tokenizer

BASE = ROOT / "results/halogen"
LABELS = {"ar": "AR", "mtp": "MTP", "mixed": "mixed"}


def manifest(logs, kld, mixed_agents):
    def stamp(name):
        return Path((logs / (name + ".log")).read_text().splitlines()[0]).name

    runs = {"kld": kld}
    for mode in LABELS:
        runs[mode] = {
            "speed": stamp(f"{mode}-speed"),
            "independent": stamp(
                "independent" if mode == "mixed" else f"{mode}-independent"
            ),
            "agents": mixed_agents if mode == "mixed" else stamp(f"{mode}-agents"),
            **{
                key: [stamp(f"{mode}-{workload or 'chat'}-{n}") for n in range(1, 4)]
                for key, (_, workload, _) in WORKLOADS.items()
            },
        }
    return runs


def validate(stamp, phase, version, mode):
    path = BASE / stamp
    meta = load(path / "run.json")
    require(
        not meta["attached"]
        and meta["engine"] == "halogen"
        and meta["version"] == version
        and meta["mode"] == ("ar" if mode == "ar" else "mtp")
        and meta["phases"] == {phase: "complete"}
        and (meta["options"].get("HALOGEN_DF2_FILE", "none") != "none")
        == (mode == "mixed"),
        path,
    )
    return path / phase


def build(runs):
    kld = runs["kld"]
    version = load(BASE / kld / "run.json")["version"]
    target = validate(kld, "kld", version, "ar")
    coverage = load(target / "coverage.json")["halogen"]
    capture = load(target / "scores.json")["capture"]
    require(
        all(
            coverage[k] == 10240
            for k in ("matched", "observed", "expected", "reference", "usable")
        )
        and not coverage["errors"]
        and capture["mode"] == "ar"
        and capture["model"] == "target"
        and hashlib.sha256((target / "raw.jsonl").read_bytes()).hexdigest()
        == capture["student_sha256"],
        target,
    )
    tokenizer = Tokenizer.from_file("data/tokenizer.json")
    expected = {key: hashes(w) if w else None for key, (_, w, _) in WORKLOADS.items()}
    result = {
        "profiles": [],
        "greedy": [],
        "independent": [],
        "conversations": [],
        "repeated": {key: [] for key in WORKLOADS},
    }
    seen = {kld}
    answers = {}
    for mode, label in LABELS.items():
        ids = runs[mode]
        name = f"Halogen HT4 {label}"
        validate(ids["speed"], "speed", version, mode)
        p = assemble(
            {"name": name, "engine": "halogen", "speed": ids["speed"], "kld": kld}
        )
        result["profiles"].append(p)
        if mode != "ar":
            result["greedy"].append(compare(p, runs["ar"]["speed"], tokenizer))
        path = validate(ids["independent"], "waves", version, mode)
        levels = waves(path)
        require(
            [r["wave"] for r in rows(path / "waves.jsonl")] == list("ABCDEFGH"), path
        )
        result["independent"].append(
            {
                "name": name,
                "engine": "halogen",
                "version": version,
                "runs": {"waves": "halogen/" + ids["independent"]},
                "waves": levels,
            }
        )
        path = validate(ids["agents"], "agents", version, mode)
        metrics, answers[mode] = agents(path)
        trace = load(path / "turns.json")["res"]
        require(
            trace["eos"] == [1]
            and sum(t["new"] for t in trace["turns"]) == 98757
            and load(path / "pool.json")["mixed"] == (mode == "mixed"),
            path,
        )
        result["conversations"].append(
            {
                "name": name,
                "engine": "halogen",
                "version": version,
                "run": "halogen/" + ids["agents"],
                "agents": metrics,
            }
        )
        for key, (_, workload, _) in WORKLOADS.items():
            result["repeated"][key].append(
                aggregate(p, ids[key], expected[key], workload)
            )
        stamps = [
            stamp for v in ids.values() for stamp in (v if isinstance(v, list) else [v])
        ]
        require(
            len(stamps) == len(set(stamps)) == 12 and not seen.intersection(stamps), ids
        )
        seen.update(stamps)
    result["matching_turns"] = {
        f"{left}_vs_{right}": sum(
            answer == answers[right][key] for key, answer in answers[left].items()
        )
        for left, right in (("ar", "mtp"), ("ar", "mixed"), ("mtp", "mixed"))
    }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--logs", type=Path)
    parser.add_argument("--kld")
    parser.add_argument("--mixed-agents")
    args = parser.parse_args()
    source = args.folder / "runs.json"
    if args.logs:
        if not args.kld or not args.mixed_agents:
            parser.error("--logs requires --kld and --mixed-agents")
        args.folder.mkdir(parents=True, exist_ok=True)
        with source.open("x") as f:
            print(
                json.dumps(manifest(args.logs, args.kld, args.mixed_agents), indent=2),
                file=f,
            )
    data = build(load(source))
    (args.folder / "ht4.json").write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n"
    )
