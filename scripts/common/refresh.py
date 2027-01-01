"""Rebuild the current dashboard additions from an explicit run manifest."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from statistics import median

from benchmark import rows
from greedy_check import compare
from latency_report import percentiles
from matrix import assemble, load, require, speed
from scores import score
from tokenizers import Tokenizer

sys.path.insert(0, "scripts")
from nemochonk.export import export as nano

sys.path.insert(0, "scripts/muse")
from export import speed as muse_speed


def waves(root, stamp, version):
    path = root / stamp
    meta = load(path / "run.json")
    require(
        meta["version"] == version and meta["phases"] == {"waves": "complete"}, path
    )
    raw = rows(path / "waves/waves.jsonl")
    levels = list(score(path / "waves/waves.jsonl"))
    require([g["concurrency"] for g in levels] in ([2, 4, 8], [2, 4, 8, 16]), path)
    for group in levels:
        require(not group["cache_unreported"] and not group["cached_tokens"], path)
        group["ttft"] = percentiles(
            r["first"] - r["start"]
            for w in raw
            if w["concurrency"] == group["concurrency"]
            for r in w["requests"]
        )
    return levels


def build(ids):
    result = {"profiles": [], "greedy": [], "independent": []}
    tokenizer = Tokenizer.from_file("data/tokenizer.json")
    for item in ids["qwen"]:
        engine = item["engine"]
        root = Path("results", engine)
        stamp = item["speed"]
        path = root / stamp
        meta = load(path / "run.json")
        entry = {"name": item["name"], "engine": engine, "speed": stamp}
        require(meta["phases"] == {"speed": "complete"} and not meta["attached"], path)
        if item.get("kld"):
            teacher = load(root / item["kld"] / "run.json")
            require(
                teacher["mode"] == "ar"
                and teacher["options"].get("HALOGEN_IMAGE")
                == meta["options"].get("HALOGEN_IMAGE"),
                path,
            )
            coverage = load(root / item["kld"] / "kld/coverage.json")[engine]
            expected = 1179 if engine == "fastasfuck" else 10240
            require(coverage["matched"] == expected and not coverage["errors"], path)
            p = assemble(dict(**entry, kld=item["kld"]))
        else:
            p = dict(
                **entry,
                version=meta["version"],
                mode=meta["mode"],
                rates=speed(path / "speed", engine),
                kld=None,
                quality=None,
                quality_mode=None,
            )
        require(p["rates"]["zero"] == 18, path)
        result["profiles"].append(p)
        if item.get("ar"):
            result["greedy"].append(compare(p, item["ar"], tokenizer))
        if item.get("text_ar"):
            baseline = root / item["text_ar"]
            ar = load(baseline / "run.json")
            require(
                ar["mode"] == "ar"
                and ar["version"] == meta["version"]
                and ar["options"] == meta["options"]
                and ar["phases"] == {"speed": "complete"}
                and speed(baseline / "speed", engine)["zero"] == 18,
                baseline,
            )
            pairs = zip(
                rows(baseline / "speed/speed.jsonl"),
                rows(path / "speed/speed.jsonl"),
                strict=True,
            )
            p["text_parity"] = {
                "ar": item["text_ar"],
                "matches": sum(a["text"] == b["text"] for a, b in pairs),
            }
        if item.get("waves"):
            wave = item["waves"]
            other = load(root / wave / "run.json")
            require(
                other["mode"] == meta["mode"]
                and all(
                    other["options"].get(k) == meta["options"].get(k)
                    for k in ("QUANT", "HALOGEN_IMAGE", "checkpoint")
                ),
                wave,
            )
            result["independent"].append(
                {
                    "name": p["name"],
                    "engine": engine,
                    "version": p["version"],
                    "runs": {"waves": engine + "/" + wave},
                    "waves": waves(root, wave, p["version"]),
                }
            )
    result["nano"] = nano(
        [
            Path("results/nemochonk", name, stamp)
            for name, stamps in ids["nano"].items()
            for stamp in stamps
        ],
        crucible_version="0.63.0",
        versions=ids.get("nano_versions"),
    )
    root = Path("results/muse-glimmer-1.5/libosmos")
    runs = ids["muse"]
    target = load(root / runs["speed"] / "run.json")
    for phase, stamp in runs.items():
        meta = load(root / stamp / "run.json")
        require(
            meta["version"] == "0.39.1"
            and meta["phases"] == {phase: "complete"}
            and meta["sdk_build"]
            and meta["mode"] == ("ar" if phase == "kld" else "dflash2")
            and all(
                meta[key] == target[key]
                for key in (
                    "sha256",
                    "revision",
                    "osmos-serve_sha256",
                    "osmos-api_sha256",
                )
            )
            and (phase == "kld" or meta["draft_sha256"] == target["draft_sha256"]),
            stamp,
        )
    kl = load(root / runs["kld"] / "kld/scores.json")
    require(kl["positions"] == 10240, runs)
    result["muse"] = dict(
        engine="libosmos",
        version="0.39.1",
        quant="INT4-Q4_K",
        mode="dflash2",
        runs=runs,
        quality={
            k: kl[k]
            for k in (
                "mean",
                "ci95",
                "top1",
                "decided_flips",
                "decided_total",
                "positions",
            )
        },
        **muse_speed(root / runs["speed"] / "speed", "libosmos"),
        waves=waves(root, runs["waves"], "0.39.1") if "waves" in runs else [],
    )
    root = Path("results/deepseek-1214/htr-155")
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "speed.json"
        subprocess.run(
            [sys.executable, "scripts/htr/export.py", root / ids["htr"], out],
            check=True,
            env=dict(os.environ, HTR_VERSION="0.0.7"),
        )
        result["htr"] = load(out)
    result["load"] = []
    for workload, stamp in ids["htrLoad"].items():
        levels = waves(root, stamp, "0.0.7")
        result["load"].append(
            {
                "profile": "htr-155",
                "workload": workload,
                "runs": [stamp],
                "levels": [dict(**g, overlap=[g["min_peak_overlap"]]) for g in levels],
            }
        )
    if "dense" in ids:
        result["dense"] = dense(ids["dense"])
    return result


def dense(ids):
    root = Path("results/qwen3.8-27b/halogen")
    meta = load(root / ids["speed"] / "run.json")
    for phase, stamp in ids.items():
        run = load(root / stamp / "run.json")
        require(
            run["phases"] == {phase: "complete"}
            and run["model"] == "Qwen3.8-27B"
            and run["mode"] == "mtp"
            and run["revision"] == meta["revision"]
            and run["options"]["HALOGEN_IMAGE"] == meta["options"]["HALOGEN_IMAGE"]
            and run["options"]["QUANT"] == "ht4"
            and run["options"]["prompt_cache"] == 0,
            stamp,
        )
    folder = root / ids["speed"] / "speed"
    rates = speed(folder, "halogen")
    require(rates["zero"] == 18, folder)
    samples = rows(folder / "speed.jsonl")
    cases = []
    for i, case in enumerate(rates["cases"]):
        times = [r["ttft"] for r in samples[i::6]]
        cases.append(
            {
                "name": case["case"],
                "input": case["input_tokens"],
                "ttft": median(times),
                "ttft_range": [min(times), max(times)],
                **{k: v for k, v in case.items() if "_tps" in k},
            }
        )
    levels = waves(root, ids["waves"], meta["version"])
    return {
        "profile": "halogen",
        "run": ids["speed"],
        "version": meta["version"],
        "revision": meta["revision"],
        "repository": meta["repository"],
        "cases": cases,
        "decode": rates["decode"],
        "prefill": rates["prefill"],
        "load": [
            {
                "profile": "halogen",
                "workload": "independent",
                "runs": [ids["waves"]],
                "levels": [dict(**g, overlap=[g["min_peak_overlap"]]) for g in levels],
            }
        ],
    }


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    (folder / "refresh.json").write_text(
        json.dumps(build(load(folder / "runs.json")), indent=2, allow_nan=False) + "\n"
    )
