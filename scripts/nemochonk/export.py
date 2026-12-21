"""Write public, model-checked screening data from explicit completed run paths."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from benchmark import NEMO, NEMO_PROFILES, ROOT, rows
from nano import message


def export(paths):
    table = {}
    fixtures = ROOT / "data/nemochonk/tasks.json"
    for path in paths:
        meta = json.loads((path / "run.json").read_text())
        profile = meta["profile"]
        engine, quant, revision = NEMO_PROFILES[profile]
        if (
            path.resolve().parent != ROOT / "results/nemochonk" / profile
            or meta["model"] != NEMO
            or meta["engine"] != engine
            or meta["options"]["QUANT"] != quant
            or meta["revision"] != revision
            or meta["mode"] != "mtp"
            or meta["reasoning_effort"] != "low"
            or meta["attached"]
            or meta["version"] != ("2.1.1" if profile == "faf" else "0.3.0")
        ):
            raise ValueError(f"unexpected model or configuration in {path}")
        (phase,) = meta["phases"]
        entry = table.setdefault(
            profile, {"quant": quant, "version": meta["version"], "runs": {}}
        )
        if phase in entry["runs"] or meta["phases"][phase] != "complete":
            raise ValueError(f"duplicate or incomplete phase in {path}")
        entry["runs"][phase] = path.name
        folder = path / phase
        if phase == "speed":
            samples = rows(folder / "speed.jsonl")
            if not meta["speed_protocol"].get("short") or [
                r["case"] for r in samples
            ] != ["prose_4k", "code_4k"]:
                raise ValueError("expected short screen")
            entry["speed"] = []
            for r in samples:
                prompt = message(
                    (ROOT / "data/speed" / (r["case"] + ".txt")).read_text()
                )
                if (
                    r["prompt_sha256"] != hashlib.sha256(prompt.encode()).hexdigest()
                    or r["model"] != NEMO
                    or r["output_tokens"] != 128
                    or r.get("cached")
                ):
                    raise ValueError("invalid speed request")
                entry["speed"].append(
                    {
                        k: r[k]
                        for k in ("input_tokens", "prefill_tps", "decode_tps", "ttft")
                    }
                )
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
                r["model"] != NEMO for r in waves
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
    return [dict(profile=p, **table[p]) for p in NEMO_PROFILES if p in table]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(export(args.paths), indent=2, allow_nan=False) + "\n"
    )
