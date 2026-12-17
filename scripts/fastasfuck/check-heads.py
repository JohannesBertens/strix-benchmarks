"""Compare greedy text for the eight accelerator combinations on short fixtures.

Run with PYTHONPATH=scripts .venv/bin/python scripts/fastasfuck/check-heads.py.
These one-launch diagnostics are excluded from the three-launch matrix.
"""

import datetime
import fcntl
import itertools
import os
import re
import tempfile
from pathlib import Path

from common.benchmark import PY, ROOT, VERSIONS, endpoint, rows, run, write

KEYS = ("draft-head-2stage", "lm-head-2stage", "suffix-draft")


def main():
    os.chdir(ROOT)
    engine = "fastasfuck"
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S.%fZ")
    out = ROOT / "results" / engine / stamp / "heads"
    source = Path("scripts/fastasfuck/qwen.conf").read_text()
    base = "\n".join(
        line for line in source.splitlines() if re.split(r"\s*=", line)[0] not in KEYS
    )
    with (
        (ROOT / "results/.lock").open("a") as lock,
        tempfile.TemporaryDirectory() as work,
    ):
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        out.mkdir(parents=True)
        print(out.parent, flush=True)
        config = Path(work) / "heads.conf"
        os.environ.update(MODE="mtp", FAF_CONFIG=str(config))
        for values in itertools.product(("off", "on"), repeat=3):
            settings = dict(zip(KEYS, values, strict=True))
            path = out / "-".join(values)
            path.mkdir()
            write(
                path / "settings.json",
                {
                    "version": os.getenv("VERSION", VERSIONS[engine]),
                    "mode": "mtp",
                    "options": settings,
                },
            )
            config.write_text(
                base
                + "\n"
                + "".join(f"{key} = {value}\n" for key, value in settings.items())
            )
            with endpoint(engine, "speed", path, False) as model:
                run(
                    PY,
                    "scripts/common/bench-speed.py",
                    path,
                    "--repeat",
                    "1",
                    "--engine",
                    engine,
                    "--model",
                    model,
                    "--short",
                )
            samples = rows(path / "speed.jsonl")
            if len(samples) != 2 or any(
                r["output_tokens"] != 128 or r["cached"] != 0 for r in samples
            ):
                raise ValueError(f"Incomplete or cached sample in {path}")
            print(path.name, flush=True)


if __name__ == "__main__":
    main()
