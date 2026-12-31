"""Export validated 30–31 December release checks from the repository root."""

import json
from pathlib import Path
from statistics import median

from tool_report import collect

OUT = Path("results/reference/20261230T201942Z")
RUNS = {
    "qwen": [
        ("Halogen 0.27.0 · HT4 MTP", "halogen/20261231T011529.987163Z"),
        ("Crucible 0.63.0 · EXL3 AR", "crucible/20261231T022905.221297Z"),
        ("Crucible 0.63.0 · EXL3 DFlash2", "crucible/20261231T023517.130144Z"),
    ],
    "nano": [
        ("Crucible 0.63.0 · 4.41 bpw", "nemochonk/crucible/20261231T031154.601466Z"),
        ("Loom 0.3.0 · UD-Q4_K_XL", "nemochonk/loom-q4/20261231T020730.516094Z"),
    ],
    "muse": [
        (
            "libosmos 0.39.1 · INT4 SDK",
            "muse-glimmer-1.5/libosmos/20261230T215507.247578Z",
        ),
        (
            "libosmos 0.39.1 · INT4 Fedora",
            "muse-glimmer-1.5/libosmos/20261230T210207.513379Z",
        ),
    ],
    "htr": [
        (
            "HTR 0.0.7 · 1.55 bpw DSpark-5",
            "deepseek-1214/htr-155/20261230T202056.227836Z",
        )
    ],
}


def speed(name, folder):
    root = Path("results") / folder
    if json.loads((root / "run.json").read_text())["phases"]["speed"] != "complete":
        raise ValueError(folder)
    path = root / "speed/speed.jsonl"
    rows = list(map(json.loads, path.read_text().splitlines()))
    if len(rows) != 18 or any(
        r["cached"] != 0 or r["output_tokens"] != 128 for r in rows
    ):
        raise ValueError(folder)
    cases = json.loads((root / "speed/summary.json").read_text())
    if len(cases) != 6 or any(c["runs"] != 3 or c["cached"] != 0 for c in cases):
        raise ValueError(folder)
    return {
        "name": name,
        "source": str(path),
        **{
            key: median(c[key + "_tps"] for c in cases) for key in ("decode", "prefill")
        },
    }


def main():
    sources = [
        Path(row["source"])
        for row in json.loads(
            Path("results/reference/20261225T215937Z/tools.json").read_text()
        )
    ]
    sources[2] = Path("results/muse-glimmer-1.5/libosmos/20261230T223256.945872Z")
    data = {
        "speed": {key: [speed(*pair) for pair in runs] for key, runs in RUNS.items()},
        "tools": collect(sources, bounded=True)[2],
    }
    with (OUT / "release.json").open("x") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
