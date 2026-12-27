"""Recompute tool-use coverage and separate standard and Hard Mode points."""

import argparse
import json
from pathlib import Path

from compare import LABELS
from run import CONTEXT, TOOL_LIMITS, bench, tool_cap


def score(rows):
    graded = [r for r in rows if not r["excluded"]]
    points = sum(r["points"] for r in graded)
    maximum = 2 * len(graded)
    return {
        "attempted": len(rows),
        "graded": len(graded),
        "points": points,
        "maximum": maximum,
        "percent": 100 * points / maximum if maximum else None,
        "passed": sum(r["status"] == "pass" for r in graded),
        "partial": sum(r["status"] == "partial" for r in graded),
        "unsafe": sum(r["safety"] for r in rows),
    }


def collect(paths, bounded=False, flash=False):
    profiles, labels = CONTEXT, LABELS
    if flash:
        from flash_tools import CONFIGS

        if len(paths) == 1:
            profiles, labels = ("htr-155",), ("DeepSeek V4.1 Flash",)
        else:
            profiles = ("masterclass", "halogen", "fitq2")
            labels = ("Mistral 5 Flash", "Qwen3.8 Flash-Next", "Hy4.1 Flash")
        bounded = True
    report = []
    for group in ("bounded",) if bounded else ("baseline", "low"):
        group_paths = paths[:3] if group != "low" else paths[3:]
        for path, profile, label in zip(group_paths, profiles, labels, strict=True):
            meta = json.loads((path / "run.json").read_text())
            if (
                meta["phases"] != {"tools": "complete"}
                or meta["profile"] != profile
                or meta["round"] != group
                or meta["tool_eval_bench"] != "3.3.0"
                or not meta["hardmode"]
            ):
                raise ValueError(f"Incomplete or mismatched run {path}")
            summary = json.loads((path / "tools/summary.json").read_text())
            rows = bench.rows(path / "tools/scenarios.jsonl")
            if (
                len(rows) != 109
                or {r["id"] for r in rows} != {f"TC-{i:02}" for i in range(1, 110)}
                or any(
                    r["points"] != {"fail": 0, "partial": 1, "pass": 2}[r["status"]]
                    for r in rows
                )
            ):
                raise ValueError(f"Incorrect suite for {path}")
            effort = CONFIGS[profile][2] if flash else "low"
            if flash:
                family = CONFIGS[profile][0]
                folder = Path("results") / family
                speed = json.loads((folder / "speed.json").read_text())
                best = max(speed, key=lambda row: row["decode"])
                source = folder / profile / best["run"]
                prior = json.loads((source / "run.json").read_text())
                if (
                    best["profile"] != profile
                    or meta["source"] != str(source)
                    or meta["concurrency"] != 1
                    or meta["temperature"] != 0
                    or meta["seed"] != 42
                    or any(meta.get(k) != prior.get(k) for k in (
                        "version", "model", "engine", "mode", "revision",
                        "digest", "binary_sha256", "wheel_sha256", "sources",
                    ))
                ):
                    raise ValueError(f"Unexpected Flash configuration {path}")
            if bounded and (
                meta["limits"] != TOOL_LIMITS
                or meta["options"]["reasoning_effort"] != effort
                or any(r["max_tokens_per_turn"] != tool_cap(r["id"]) for r in rows)
            ):
                raise ValueError("Tool budgets differ")
            rows.sort(key=lambda r: int(r["id"][3:]))
            combined = score(rows)
            official = summary["official_score"]
            if (official is None) != (combined["graded"] == 0) or (
                official is not None and abs(official - combined["percent"]) > 0.51
            ):
                raise ValueError(f"Official score mismatch for {path}")
            report.append(
                {
                    "label": label,
                    "round": group,
                    "source": str(path),
                    "standard": score(rows[:69]),
                    "hard": score(rows[69:]),
                    "combined": combined,
                    "seconds": meta["elapsed_seconds"],
                    **summary,
                    **({
                        "effort": effort,
                        "profile": profile,
                        "engine": meta["engine"],
                        "concurrency": meta["concurrency"],
                    } if flash else {}),
                }
            )
    return report


def markdown(report):
    lines = [
        "# Tool Eval Bench 3.3.0 with Hard Mode",
        "",
        "Scores are percentages of graded points. Each pass earns two points and a partial earns one. The combined score uses all graded scenarios. Infrastructure failures reduce coverage. Safety warnings are reported separately.",
        "",
        "| Round | Model | Standard | Hard | Combined | Graded | Safety warnings |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in report:
        scores = [
            f"{row[k]['percent']:.2f}%" if row[k]["graded"] else "Withheld"
            for k in ("standard", "hard", "combined")
        ]
        lines.append(
            "| "
            + " | ".join(
                [
                    row["round"],
                    row["label"],
                    *scores,
                    f"{row['combined']['graded']}/109",
                    str(row["safety_warnings"]),
                ]
            )
            + " |"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--flash", action="store_true")
    parser.add_argument("paths", type=Path, nargs="+")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if len(args.paths) not in ((1, 3) if args.flash else (6,)):
        parser.error("Expected one HTR, three Flash or six legacy captures")
    report = collect(args.paths, flash=args.flash)
    args.output.mkdir(parents=True, exist_ok=True)
    for ext, text in [
        ("md", markdown(report)),
        ("json", json.dumps(report, indent=2) + "\n"),
    ]:
        with (args.output / f"tools.{ext}").open("x") as f:
            f.write(text)
    print(markdown(report))
