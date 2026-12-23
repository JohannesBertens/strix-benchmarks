"""Publish only a complete three-phase, five-engine Muse dataset."""

import argparse
import json
import sys
from pathlib import Path
from statistics import median

from driver import MODEL, SOURCES, b, draft, sha, weights
from scores import score as pool

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reference"))
from score import read, score

DATA = Path("data/muse-glimmer-1.5")
SPEED = json.loads((DATA / "speed.json").read_text())
CASES = [f"{kind}_{size}k" for size in (4, 32, 128) for kind in ("prose", "code")]


def speed(path, engine):
    rows = b.rows(path / "speed.jsonl")
    if [(r["repeat"], r["case"]) for r in rows] != [
        (n, c) for n in range(1, 4) for c in CASES
    ]:
        raise ValueError(f"{path}: incomplete speed suite")
    overhead = 152 if engine in SOURCES else 141
    cases = []
    for i, name in enumerate(CASES):
        samples = rows[i::6]
        for r in samples:
            if (
                r["model"] != MODEL
                or r["output_tokens"] != 128
                or b.cached_tokens(r) != 0
                or r["prompt_sha256"] != SPEED[name]["sha256"]
                or r["input_tokens"] != SPEED[name]["tokens"] + overhead
            ):
                raise ValueError(
                    f"{path}: {name} has unexpected prompt, model or cache"
                )
        case = {"name": name, "input": samples[0]["input_tokens"]}
        for metric in ("decode_tps", "prefill_tps", "ttft"):
            values = [r[metric] for r in samples]
            case[metric] = median(values)
            case[metric + "_range"] = [min(values), max(values)]
        cases.append(case)
    return {
        "cases": cases,
        "decode": median(c["decode_tps"] for c in cases),
        "prefill": median(c["prefill_tps"] for c in cases),
    }


def export(paths):
    table = {}
    ref = DATA / "bf16-v2/top200.jsonl.gz"
    reference = sha(ref)
    manifest = json.loads((ref.parent / "manifest.json").read_text())
    fixture = DATA / "quality-v2.jsonl"
    digest = sha(fixture)
    if (
        manifest["model"] != MODEL
        or reference != manifest["sha256"]
        or digest != manifest["fixture"]
    ):
        raise ValueError("unexpected Muse teacher")
    docs = b.rows(fixture)
    teacher = read(ref, docs, True, fixture=digest)
    for path in paths:
        run = json.loads((path / "run.json").read_text())
        engine = run["engine"]
        (phase,) = run["phases"]
        _, target_digest, repo, rev, quant = weights(engine)
        if (
            path.resolve().parent != b.ROOT / "results/muse-glimmer-1.5" / engine
            or run["model"] != MODEL
            or run["screen"]
            or run["revision"] != rev
            or run["repository"] != repo
            or run["quant"] != quant
            or run["sha256"] != target_digest
            or run["version"] != b.VERSIONS[engine]
            or run["phases"][phase] != "complete"
            or run["mode"] != ("ar" if phase == "kld" else "dflash2")
            or (phase != "kld" and run["draft_sha256"] != draft(engine)[1])
        ):
            raise ValueError(path)
        row = table.setdefault(
            engine,
            {"engine": engine, "version": run["version"], "quant": quant, "runs": {}},
        )
        if phase != "kld" and row.setdefault("mode", run["mode"]) != run["mode"]:
            raise ValueError("speed and waves modes differ")
        if phase in row["runs"]:
            raise ValueError("duplicate phase")
        row["runs"][phase] = path.name
        folder = path / phase
        if phase == "speed":
            row.update(speed(folder, engine))
        elif phase == "waves":
            waves = b.rows(folder / "waves.jsonl")
            if [r["wave"] for r in waves] != list("ABCDEFGH") or any(
                r["model"] != MODEL or r["engine"] != engine or r["mode"] != run["mode"]
                for r in waves
            ):
                raise ValueError(path)
            row["waves"] = list(pool(folder / "waves.jsonl"))
            if row["waves"] != b.rows(folder / "scores.jsonl") or [
                r["concurrency"] for r in row["waves"]
            ] != [2, 4, 8, 16]:
                raise ValueError("wave scores do not match raw requests")
        elif phase == "kld":
            kl = json.loads((folder / "scores.json").read_text())
            if (
                kl["protocol"] != "v2"
                or kl["positions"] != 10240
                or kl["windows"] != 20
                or kl["reference"] != reference
                or kl["fixture"] != digest
                or kl["selected_sha256"] != sha(folder / "selected.jsonl.gz")
            ):
                raise ValueError(path)
            student = read(folder / "selected.jsonl.gz", docs, fixture=digest)
            computed = json.loads(json.dumps(score(teacher, student)))
            if any(kl[k] != value for k, value in computed.items()):
                raise ValueError("KL scores do not match selected distributions")
            row["quality"] = {
                k: kl[k]
                for k in (
                    "mean",
                    "ci95",
                    "top1",
                    "decided_flips",
                    "decided_total",
                    "positions",
                )
            }
    if set(table) != {*SOURCES, "loom", "libosmos"} or any(
        set(r["runs"]) != {"speed", "waves", "kld"} for r in table.values()
    ):
        raise ValueError("missing phases")
    return sorted(table.values(), key=lambda r: -r["decode"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(export(args.paths), indent=2, allow_nan=False) + "\n"
    )
