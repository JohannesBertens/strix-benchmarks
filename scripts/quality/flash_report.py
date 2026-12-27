"""Check Flash accuracy against the earlier bounded prompts and index the responses."""

import argparse
import json
import os
from pathlib import Path

from batching import metrics
from compare import TASKS, duration
from flash_tools import CONFIGS
from ledger import write_index
from run import BOUNDED, COUNTS, bench, summarize

PROFILES = {
    "halogen": ("Qwen3.8 Flash-Next", 1),
    "fitq2": ("Hy4.1 Flash", 2),
    "masterclass": ("Mistral 5 Flash", 1),
}
REFERENCE = Path("results/reference/20261225T215937Z/quality.json")


def prompts(rows):
    return sorted((r["id"], r["prompt_sha256"]) for r in rows)


def validate(path, profile, reference):
    label, clients = PROFILES[profile]
    family, _, effort = CONFIGS[profile]
    meta = json.loads((path / "run.json").read_text())
    folder = Path("results") / family
    speed = max(json.loads((folder / "speed.json").read_text()), key=lambda x: x["decode"])
    source = folder / profile / speed["run"]
    config = json.loads((source / "run.json").read_text())
    expected = {
        "profile": profile,
        "speed_source": str(source),
        "concurrency": clients,
        "temperature": 0,
        "options": {"reasoning_effort": effort},
        "limits": BOUNDED,
        "counts": COUNTS,
        "phases": {"quality": "complete"},
        "fixtures": json.loads((reference.parent / "run.json").read_text())["fixtures"],
    }
    if speed["profile"] != profile or any(meta[k] != v for k, v in expected.items()):
        raise ValueError(f"Incompatible run {path}")
    for k in ("engine", "model", "mode", "version", "digest", "binary_sha256", "wheel_sha256", "sources"):
        if meta.get(k) != config.get(k):
            raise ValueError(f"Unexpected {k} in {path}")
    phase = path / "quality"
    summary = json.loads((phase / "summary.json").read_text())
    data = {}
    for task, count in COUNTS.items():
        rows = data[task] = bench.rows(phase / f"{task}.jsonl")
        if (
            len(rows) != count
            or len({r["id"] for r in rows}) != count
            or prompts(rows) != prompts(bench.rows(reference / f"{task}.jsonl"))
            or summarize(rows) != summary[task]
            or any(
                r["usage"]["completion_tokens"] > BOUNDED[task]
                or r["origin"]["effort"] != effort
                or r["origin"]["limits"] != BOUNDED
                or r["clients"] > clients
                for r in rows
            )
        ):
            raise ValueError(f"Invalid {task} evidence in {path}")
    if metrics(data) != json.loads((phase / "batching.json").read_text()):
        raise ValueError(f"Invalid overlap data in {path}")
    return {
        "label": label,
        "source": (phase.resolve().relative_to(bench.ROOT) / "summary.json").as_posix(),
        "elapsed": duration(meta["elapsed_seconds"] + meta.get("previous_seconds", 0)),
        "correct": [summary[k]["correct"] for k in COUNTS],
        "truncated": sum(summary[k]["truncated"] for k in COUNTS),
        "effort": effort,
        "clients": clients,
    }


def export(paths, destination):
    baseline = json.loads(REFERENCE.read_text())["runs"][0]
    reference = Path(baseline["source"]).parent
    runs = [validate(p, profile, reference) for p, profile in zip(paths, PROFILES, strict=True)]
    payload = {"tasks": TASKS, "counts": list(COUNTS.values()), "runs": runs}
    lines = [
        "# Flash task accuracy on Strix Halo",
        "",
        "Each configuration answered the same 2,103 prompts as the December 25 bounded suite. "
        "Reasoning tokens count toward each task limit. Scores include truncated responses. "
        "The mean weights the five benchmarks equally. Tool use is scored separately.",
        "",
        "| Benchmark | " + " | ".join(r["label"] for r in runs) + " |",
        "|---|---:|---:|---:|",
    ]
    for i, (name, count) in enumerate(zip(TASKS, COUNTS.values(), strict=True)):
        values = [f"{r['correct'][i]}/{count} ({r['correct'][i]/count:.2%})" for r in runs]
        lines.append("| " + name + " | " + " | ".join(values) + " |")
    means = [sum(n/c for n, c in zip(r["correct"], COUNTS.values(), strict=True))/len(COUNTS) for r in runs]
    lines.append("| Mean | " + " | ".join(f"{m:.2%}" for m in means) + " |")
    for title, key in [("Truncated", "truncated"), ("Effort", "effort"), ("Clients", "clients"), ("Elapsed", "elapsed")]:
        lines.append("| " + title + " | " + " | ".join(str(r[key]) for r in runs) + " |")
    lines += ["", "## Evidence", ""]
    for r in runs:
        lines.append(f"- [{r['label']}]({os.path.relpath(r['source'], destination)})")
    destination.mkdir(parents=True, exist_ok=True)
    for name, text in [("quality.json", json.dumps(payload, indent=2)), ("quality.md", "\n".join(lines))]:
        with (destination / name).open("x") as f:
            print(text, file=f)
    write_index(destination / "answers.jsonl", paths)
    print("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=3)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    export(args.paths, args.destination)
