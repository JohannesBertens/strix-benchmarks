"""Index saved responses without embedding any model text."""

import argparse
import json
from pathlib import Path

from run import COUNTS, EFFORT, baseline_path, bench, origin


def records(path):
    meta = json.loads((path / "run.json").read_text())
    profile = meta.get("profile", "qwen4")
    for task in COUNTS:
        file = path / "quality" / f"{task}.jsonl"
        if not file.exists():
            continue
        for i, row in enumerate(bench.rows(file)):
            source = row.get("origin")
            if not source:
                if meta["concurrency"] != 1 or meta.get("retry_of"):
                    raise ValueError(f"Unknown original capture {file}")
                source = origin(file.parent / "work" / f"{task}-{i}.json", meta)
            source_run = Path(source["response"]).parents[2]
            yield {
                "model": meta["model"],
                "profile": profile,
                "engine": meta["engine"],
                "version": meta["version"],
                "mode": meta["mode"],
                "revision": meta.get("revision"),
                "temperature": meta["temperature"],
                "task": task,
                "id": row["id"],
                "prompt_sha256": row["prompt_sha256"],
                "correct": row["correct"],
                "finish": row["finish"],
                "usage": row["usage"],
                "clients": row.get("clients", 1),
                "run": str(source_run),
                "options": meta.get(
                    "options",
                    {
                        "spec": 7,
                        "presence_penalty": 0,
                        "chat_template_kwargs": {"enable_thinking": False},
                    },
                ),
                **source,
            }


def write_index(output, paths):
    seen = set()
    with output.open("x") as f:
        for path in paths:
            for record in records(path):
                key = record["response"]
                if key not in seen:
                    f.write(json.dumps(record) + "\n")
                    seen.add(key)
    print(output, len(seen))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("captures", nargs="*", type=Path)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    sources = [baseline_path(p) for p in EFFORT] if args.baseline else []
    write_index(args.output, sources + args.captures)
