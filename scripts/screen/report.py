"""Rebuild the release screen from a list of engine/timestamp run directories."""

import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

from release import PINS, ROOT

sys.path.insert(0, str(ROOT / "scripts/common"))
from scores import score


def load(path):
    return json.loads(path.read_text())


def rates(values):
    value = f"{median(values):.1f}"
    if len(values) > 1:
        value += f" ({min(values):.1f}–{max(values):.1f})"
    return value


def order(key):
    engine, version, mode = key
    return engine, tuple(map(int, version.split("."))), mode


def report(folder):
    speed = defaultdict(list)
    waves = []
    ids = load(folder / "runs.json")
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate run ID")
    for run in ids:
        path = ROOT / "results" / run
        meta = load(path / "run.json")
        engine, version, mode = (meta[k] for k in ("engine", "version", "mode"))
        if meta["options"].get("HALOGEN_DF2_FILE", "none") != "none":
            mode = "mixed"
        key = engine, version, mode
        if (
            engine != path.parent.name
            or version not in PINS[engine]
            or meta["attached"]
        ):
            raise ValueError(run)
        if meta["phases"] == {"waves": "complete"}:
            groups = list(score(path / "waves/waves.jsonl"))
            if [r["concurrency"] for r in groups] != [2, 4, 8] or meta["options"].get(
                "SLOTS"
            ) != "8":
                raise ValueError(run)
            waves.append((key, run, groups))
            continue
        if meta["phases"] != {"speed": "complete"} or not meta["speed_protocol"].get(
            "short"
        ):
            raise ValueError(run)
        rows = [
            json.loads(line)
            for line in (path / "speed/speed.jsonl").read_text().splitlines()
        ]
        if [(r["case"], r["input_tokens"]) for r in rows] != [
            ("prose_4k", 3669),
            ("code_4k", 5079),
        ]:
            raise ValueError(f"{run}: unexpected prompts")
        if any(r["output_tokens"] != 128 or r.get("cached") != 0 for r in rows):
            raise ValueError(f"{run}: incomplete or cached output")
        speed[key].append((run, rows))

    for engine, versions in PINS.items():
        default = "mtp" if engine == "halogen" else "dflash2"
        for version in versions:
            if (engine, version, default) not in speed:
                raise ValueError(f"Missing {engine} {version} {default}")

    lines = [
        "# December 20 release screen",
        "",
        (
            f"{len(ids) - len(waves)} independent speed launches on gfx1151. Each ran one warm-up, then "
            "3,669 prose and 5,079 code tokens in the fixed 4K suite. Each response had 128 output tokens "
            "and zero reported cached tokens. Rates are client tokens/s. Parentheses show the range around "
            "the median for repeated launches. Single launches are preliminary."
        ),
        "",
        (
            "Mixed enables Halogen’s optional DFlash2 block drafter alongside MTP. Other Halogen runs "
            "disable it. AR matches count exact completion strings against the same release’s serial run "
            "over both prompts. A dash means no serial control. No KL divergence was measured."
        ),
        "",
        "| Engine | Version | Mode | Prose decode | Code decode | Prose prefill | Code prefill | AR matches | Runs |",
        "|---|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for key in sorted(speed, key=order):
        engine, version, mode = key
        runs = speed[key]
        fields = [
            rates([rows[i][metric] for _, rows in runs])
            for metric in ("decode_tps", "prefill_tps")
            for i in (0, 1)
        ]
        match = "—"
        control = speed.get((engine, version, "ar"))
        if control and mode != "ar":
            ref = control[0][1]
            count = sum(
                r["text"] == ref[i]["text"]
                for _, rows in runs
                for i, r in enumerate(rows)
            )
            match = f"{count}/{2 * len(runs)}"
        links = " ".join(
            f"[{i}](../../{run}/speed/speed.jsonl)"
            for i, (run, _) in enumerate(runs, 1)
        )
        lines.append("| " + " | ".join([*key, *fields, match, links]) + " |")
    lines.extend(["", "## Changes in generated text", ""])
    for engine, mode in (("crucible", "dflash2"), ("halogen", "mtp")):
        previous = None
        for key in sorted(speed, key=order):
            if key[0] != engine or key[2] != mode:
                continue
            texts = [{rows[i]["text"] for _, rows in speed[key]} for i in range(2)]
            if any(len(values) > 1 for values in texts):
                lines.append(f"- {engine} {key[1]} {mode} varied between launches.")
            if previous:
                version, old = previous
                changed = [
                    name
                    for name, a, b in zip(("prose", "code"), old, texts, strict=True)
                    if a != b
                ]
                if changed:
                    lines.append(
                        f"- {engine} {mode} changed on {' and '.join(changed)} from {version} to {key[1]}."
                    )
            previous = key[1], texts
    lines.extend(
        [
            "",
            "## Short concurrent workload",
            "",
            (
                "Each cell shows aggregate decode / end-to-end tokens per second and observed peak overlap "
                "out of offered clients. For multiple waves the overlap is the minimum peak. "
                "Output totals are by concurrency, with a maximum of 4,096 tokens per group. "
                "TTFT is median time to first token at C8 in seconds. The last column counts requests "
                "reporting a cache hit and requests without counters."
            ),
            "",
            "| Engine | Version | Mode | C2 | C4 | C8 | Output C2 / C4 / C8 | C8 TTFT | Cached / unknown |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for key, run, groups in waves:
        cells = [
            f"{r['decode']:.1f} / {r['end_to_end']:.1f} ({r['min_peak_overlap']}/{r['concurrency']})"
            for r in groups
        ]
        outputs = " / ".join(str(r["output"]) for r in groups)
        ttft = f"{groups[-1]['median_ttft']:.2f}"
        cache = " / ".join(
            str(sum(r[k] for r in groups))
            for k in ("cached_requests", "cache_unreported")
        )
        lines.append(
            "| "
            + " | ".join(
                [
                    f"[{key[0]}](../../{run}/waves/scores.jsonl)",
                    *key[1:],
                    *cells,
                    outputs,
                    ttft,
                    cache,
                ]
            )
            + " |"
        )
    (folder / "report.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    report(Path(sys.argv[1]))
