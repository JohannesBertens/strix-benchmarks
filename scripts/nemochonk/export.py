"""Write public, model-checked screening data from explicit completed run paths."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from benchmark import NEMO, NEMO_PROFILES, NEMO_VERSIONS, ROOT, cached_tokens, rows
from matrix import CASES, speed
from nano import message

# Tekken counts for the unwrapped fixture texts, plus the low-effort chat template.
INPUT_COUNTS = [n + 15 for n in (3363, 4233, 28697, 36150, 115830, 146007)]


def export(paths, *, crucible_version=None, versions=None):
    table = {}
    packs = json.loads((Path(__file__).parent / "kld/packs.json").read_text())
    weights = {}
    fixtures = ROOT / "data/nemochonk/tasks.json"
    for path in paths:
        meta = json.loads((path / "run.json").read_text())
        profile = meta["profile"]
        (phase,) = meta["phases"]
        engine, quant, revision = NEMO_PROFILES[profile]
        ciru = profile.startswith("ciru-")
        version = "0.3.0+ciru.5" if ciru else NEMO_VERSIONS[engine]
        if versions and engine in versions:
            version = versions[engine]
        if engine == "crucible" and crucible_version is not None:
            version = crucible_version
        if (
            path.resolve().parent != ROOT / "results/nemochonk" / profile
            or meta["model"] != NEMO
            or meta["engine"] != engine
            or meta["options"]["QUANT"] != quant
            or meta["revision"] != revision
            or meta["mode"] != ("ar" if phase == "kld" else "mtp")
            or (phase != "kld" and meta["reasoning_effort"] != "low")
            or meta["attached"]
            or meta["version"]
            != (NEMO_VERSIONS[engine] if ciru and phase == "kld" else version)
        ):
            raise ValueError(f"unexpected model or configuration in {path}")
        entry = table.setdefault(
            profile, {"quant": quant, "version": version, "runs": {}}
        )
        if phase in entry["runs"] or meta["phases"][phase] != "complete":
            raise ValueError(f"duplicate or incomplete phase in {path}")
        entry["runs"][phase] = path.name
        folder = path / phase
        if phase == "speed":
            samples = rows(folder / "speed.jsonl")
            short = meta["speed_protocol"].get("short", False)
            names = CASES[:2] if short else CASES
            repeats = 1 if short else 3
            if (
                meta["speed_protocol"]["repeats"] != repeats
                or [r["case"] for r in samples] != names * repeats
            ):
                raise ValueError(f"incomplete speed suite in {path}")
            for i, name in enumerate(names):
                prompt = message((ROOT / "data/speed" / (name + ".txt")).read_text())
                digest = hashlib.sha256(prompt.encode()).hexdigest()
                for r in samples[i :: len(names)]:
                    if (
                        r["prompt_sha256"] != digest
                        or r["model"] != NEMO
                        or r["output_tokens"] != 128
                        or cached_tokens(r) != 0
                    ):
                        raise ValueError(f"invalid speed request in {path}: {name}")
            if short:
                entry["speed"] = [
                    {
                        k: r[k]
                        for k in ("input_tokens", "prefill_tps", "decode_tps", "ttft")
                    }
                    for r in samples
                ]
            else:
                rates = speed(folder, engine, input_counts=INPUT_COUNTS)
                entry["speed"] = rates.pop("cases")
                for i, case in enumerate(entry["speed"]):
                    case["ttft"] = median(r["ttft"] for r in samples[i :: len(CASES)])
                entry["overall"] = rates
        elif phase == "kld":
            manifest = ROOT / "data/nemochonk/native-v2/manifest.json"
            evidence = json.loads((folder / "provenance.json").read_text())
            weights[profile] = evidence["weights"]
            if ciru and (
                evidence["head"] != "native llm.logits" or evidence["draft_depth"] != 0
            ):
                raise ValueError(f"unexpected Ciru capture in {path}")
            if profile in packs and weights[profile] != packs[profile]:
                raise ValueError(f"unexpected weights in {path}")
            kl = json.loads((folder / "scores.json").read_text())
            if (
                meta["kld_version"] != "nano-native-v2"
                or evidence["profile"] != profile
                or len(evidence["windows"]) != 20
                or evidence["manifest_sha256"]
                != hashlib.sha256(manifest.read_bytes()).hexdigest()
                or kl["fixture_sha256"]
                != json.loads(manifest.read_text())["fixture_sha256"]
                or kl["positions"] != 10240
                or [(r["w"], r["positions"]) for r in kl["windows"]]
                != [(w, 512) for w in range(20)]
                or not 0 <= kl["top200_tail_kl"] <= kl["full_kl"] + 1e-10
                or not 0 <= kl["top1"] <= 1
                or not 0 <= kl["confident_flips"] <= kl["confident"] <= 10240
            ):
                raise ValueError(f"invalid Nano KLD evidence in {path}")
            entry["kld"] = {
                key: value
                for key, value in kl.items()
                if key not in {"windows", "fixture_sha256"}
            }
        elif phase == "tasks":
            score = json.loads((folder / "summary.json").read_text())
            answers = rows(folder / "answers.jsonl")
            if (
                score["sha256"] != hashlib.sha256(fixtures.read_bytes()).hexdigest()
                or [[r["question"], r["expected"]] for r in answers]
                != json.loads(fixtures.read_text())
                or any(r["model"] != NEMO for r in answers)
            ):
                raise ValueError("different task fixtures")
            entry["passed"] = sum(r["correct"] for r in answers)
            entry["total"] = len(answers)
        elif phase == "waves":
            waves = rows(folder / "waves.jsonl")
            if [r["wave"] for r in waves] != list("ABCDEF") or any(
                r["model"] != NEMO
                or r["engine"] != engine
                or r["mode"] != "mtp"
                or r["api"] != "chat"
                for r in waves
            ):
                raise ValueError("unexpected chat waves")
            from scores import score as pool

            entry["waves"] = [
                {
                    k: r[k]
                    for k in (
                        "concurrency",
                        "end_to_end",
                        "decode",
                        "median_ttft",
                        "min_peak_overlap",
                    )
                }
                for r in pool(folder / "waves.jsonl")
            ]
        else:
            raise ValueError(phase)
    if (
        "gufo" in weights
        and "loom-q4" in weights
        and weights["gufo"] != weights["loom-q4"]
    ):
        raise ValueError("Gufo and Loom Q4 target shards differ")
    return [dict(profile=p, **table[p]) for p in NEMO_PROFILES if p in table]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--dashboard",
        action="store_true",
        help="validate all eight profiles and applicable phases",
    )
    args = parser.parse_args()
    profiles = export(args.paths)
    if args.dashboard and (
        len(profiles) != len(NEMO_PROFILES)
        or any(
            set(p["runs"])
            != (
                {"speed", "kld"}
                if p["profile"].startswith("ciru-")
                else {"speed", "tasks", "waves", "kld"}
            )
            or p.get("overall", {}).get("zero") != 18
            for p in profiles
        )
    ):
        parser.error("dashboard requires every full phase")
    args.output.write_text(json.dumps(profiles, indent=2, allow_nan=False) + "\n")
