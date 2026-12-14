"""Check PR metadata only. Never import or execute the proposed benchmark code."""

import argparse
import json
import os
import subprocess
from pathlib import Path

ENGINES = set(
    "crucible fastasfuck gufo halogen libosmos libstrix llama.cpp loom mbufo paoai".split()
)
START = {"fastasfuck/qwen.conf", "paoai/entrypoint.sh", "paoai/single.sh"}
BENCH = set(
    """
crucible/speed.py fastasfuck/collect.py halogen/offline.py
libosmos/offline.py libosmos/speed.py libstrix/short.py libstrix/spec.py
loom/bench.py loom/capture.c loom/patch.py loom/run.sh loom/prepare.py
mbufo/mbufo-kld.patch
""".split()
)
COMMON = set(
    """
bench-speed.py bench_kld.py benchmark.py chat.py kld_ref.py needle.py run.py
score_kld.py scores.py smoke.py verify.py
""".split()
)


def classify(path):
    parts = path.split("/")
    if len(parts) != 3 or parts[0] != "scripts":
        return None
    _, engine, file = parts
    if engine == "common" and file in COMMON:
        return "benchmark", None
    if engine not in ENGINES:
        return None
    name = engine + "/" + file
    if file == "start.sh" or name in START:
        return "startup", engine
    if file == "benchmark.sh" or name in BENCH:
        return "benchmark", engine
    return None


def check(files):
    scopes, engines = set(), set()
    for path, status in files:
        kind = classify(path)
        if not kind or status != "modified":
            return f"Out of scope or not an existing file edit: {ascii(path)}"
        scope, engine = kind
        scopes.add(scope)
        if engine:
            engines.add(engine)
    if len(scopes) != 1 or len(engines) > 1:
        return "Choose one scope and at most one engine."
    return None


def local(base):
    raw = subprocess.check_output(
        ["git", "diff", "--no-renames", "--name-status", "-z", base + "...HEAD", "--"]
    )
    fields = os.fsdecode(raw).split("\0")[:-1]
    return [
        (path, "modified" if code == "M" else code)
        for code, path in zip(fields[::2], fields[1::2])
    ]


def remote():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    pr = event["pull_request"]
    route = f"repos/{os.environ['GITHUB_REPOSITORY']}/pulls/{int(event['number'])}"

    def gh(*args):
        return json.loads(subprocess.check_output(["gh", "api", *args]))

    pages = gh("--paginate", "--slurp", route + "/files?per_page=100")
    files = [(f["filename"], f["status"]) for page in pages for f in page]
    current = gh(route)
    if (
        current["head"]["sha"] != pr["head"]["sha"]
        or current["base"]["sha"] != pr["base"]["sha"]
    ):
        raise SystemExit("PR changed during inspection. Skipping stale event.")
    if len(files) != current["changed_files"] and len(files) < 3000:
        raise SystemExit("Incomplete file list. Review manually.")
    reason = check(files)
    if reason and current["state"] == "open":
        gh("--method", "PATCH", route, "-f", "state=closed")
    return reason


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event", action="store_true")
    parser.add_argument("base", nargs="?", default="origin/main")
    args = parser.parse_args()
    error = remote() if args.event else check(local(args.base))
    if error:
        raise SystemExit(error)
    print("PR paths passed. Review the diff for scope and measurement validity.")
