"""Run upstream's seeded workload with local prompt IDs and record stream overlap."""

import json
import os
import sys
import tempfile
from pathlib import Path

src = Path(os.environ["OSMOS_SRC"]).resolve()
out = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(src / "tools/serve"))
import agent_bench

intervals = {}


class TimedMulti(agent_bench.Multi):
    def wait(self, rid, *args, **kwargs):
        response = super().wait(rid, *args, **kwargs)
        times = response["times"]
        if times:
            intervals[rid] = (times[0], times[-1])
        return response


def main():
    agent_bench.Multi = TimedMulti
    with tempfile.TemporaryDirectory() as tmp:
        for name, kind, n in (("calib16k", "prose", 16384), ("p8192", "code", 8192)):
            ids = agent_bench.read_ids(f"data/speed/{kind}_32k.ids")[:n]
            if len(ids) != n:
                raise ValueError(f"short fixture: {kind}")
            Path(tmp, name + ".txt").write_text(",".join(map(str, ids)))
        sys.argv = [
            "agent_bench.py",
            "--config",
            os.environ["OSMOS_PACK"],
            "--exe",
            str(src / "bin/osmos-serve"),
            "--prompts",
            tmp,
            "--dspark",
            "inline",
            "--agents",
            "4",
            "--turns",
            "8",
            "--seed",
            "1",
            "--ctx",
            "65536",
            "--slots",
            "off",
            "--budget",
            "96",
            "--json",
            str(out / "turns.json"),
        ]
        if agent_bench.main() or len(intervals) != 32:
            raise RuntimeError("expected 32 completed libosmos turns")
    origin = min(start for start, _ in intervals.values())
    (out / "streams.json").write_text(
        json.dumps(
            {
                rid: [start - origin, end - origin]
                for rid, (start, end) in sorted(intervals.items())
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
