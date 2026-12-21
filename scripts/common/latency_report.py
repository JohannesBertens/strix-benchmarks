"""Recompute the December Qwen4 speed and four-agent comparison."""

import json
import re
import sys
from pathlib import Path
from statistics import median

from benchmark import ROOT, cached_tokens, rows
from scores import score


def percentiles(values):
    # Match the order statistics in libosmos tools/serve/drive.py.
    ordered = sorted(values)
    return [ordered[round(p / 100 * (len(ordered) - 1))] for p in (50, 95, 99)]


def agents(path):
    # Retain only the numeric pool diagnostic from the local launch log.
    pool = path / "pool.json"
    if not pool.exists() and path.parent.parent.name == "halogen":
        log = (path / "server.log").read_text()
        match = re.search(r"kv pool: (\d+) positions,", log)
        mixed = bool(re.search(r"df2: /draft.hgn: .*mixed=1 ", log))
        options = json.loads((path.parent / "run.json").read_text())["options"]
        if not match or mixed != (options.get("HALOGEN_DF2_FILE", "none") != "none"):
            raise ValueError(f"{path}: inconsistent pool or drafter diagnostics")
        pool.write_text(json.dumps({"tokens": int(match[1]), "mixed": mixed}) + "\n")
    if not pool.exists():
        match = re.search(
            r"NOTE kv-pool: (\d+) pages \((\d+) tokens, [0-9.]+ GiB; page=(\d+)\)",
            (path / "server.log").read_text(),
        )
        if not match:
            raise ValueError(f"{path}: missing pool diagnostic")
        pages, tokens, size = map(int, match.groups())
        pool.write_text(
            json.dumps({"pages": pages, "tokens": tokens, "page_size": size}) + "\n"
        )
    capacity = json.loads(pool.read_text())
    if (
        "pages" in capacity
        and capacity["pages"] * capacity["page_size"] != capacity["tokens"]
    ):
        raise ValueError(f"{path}: inconsistent pool size")
    data = json.loads((path / "turns.json").read_text())
    res = data["res"]
    turns = res["turns"]
    windows = list(json.loads((path / "streams.json").read_text()).values())
    expected = {(a, t) for a in range(4) for t in range(8)}
    if (
        res["errors"]
        or len(turns) != 32
        or len(windows) != 32
        or {(t["agent"], t["turn"]) for t in turns} != expected
        or any(t["tokens"] < 1 or not 0 <= t["first"] <= t["done"] for t in turns)
        or any(not 0 <= start <= end for start, end in windows)
    ):
        raise ValueError(f"{path}: incomplete conversation")
    peak = max(sum(a <= start <= b for a, b in windows) for start, _ in windows)
    return {
        "pool": capacity["tokens"],
        "wall": res["wall"],
        "peak": peak,
        "ttft": percentiles(t["first"] for t in turns),
        "done": percentiles(t["done"] for t in turns),
        "reused": sum(t["turn"] > 0 and t["reused"] > 0 for t in turns),
        "output": sum(t["tokens"] for t in turns),
    }, {(t["agent"], t["turn"]): t["hash"] for t in turns}


def speed(path, short):
    raw = rows(path / "speed.jsonl")
    cases = [
        f"{kind}_{size}"
        for size in (["4k"] if short else ["4k", "32k", "128k"])
        for kind in ("prose", "code")
    ]
    repeats = 1 if short else 3
    if [(r["repeat"], r["case"]) for r in raw] != [
        (i, case) for i in range(1, repeats + 1) for case in cases
    ] or any(cached_tokens(r) != 0 or r["output_tokens"] != 128 for r in raw):
        raise ValueError(f"{path}: unexpected or cached speed requests")
    cases_data = []
    for case in cases:
        values = [r for r in raw if r["case"] == case]
        if len({r["input_tokens"] for r in values}) != 1:
            raise ValueError(f"{path}: inconsistent prompt length")
        cases_data.append(
            {
                "case": case,
                "inputs": values[0]["input_tokens"],
                "decode": median(r["decode_tps"] for r in values),
                "prefill": median(r["prefill_tps"] for r in values),
            }
        )
    return {"repeats": repeats, "cases": cases_data}


def waves(path):
    raw = rows(path / "waves.jsonl")
    groups = list(score(path / "waves.jsonl"))
    if [g["concurrency"] for g in groups] != [2, 4, 8, 16]:
        raise ValueError(f"{path}: missing waves")
    for group in groups:
        clients = group["concurrency"]
        group["ttft"] = percentiles(
            r["first"] - r["start"]
            for w in raw
            if w["concurrency"] == clients
            for r in w["requests"]
        )
    return groups


def analyze(folder):
    profiles = {}
    hashes = {}
    for run in json.loads((folder / "runs.json").read_text()):
        root = ROOT / "results" / run
        meta = json.loads((root / "run.json").read_text())
        (phase,) = meta["phases"]
        engine, version = meta["engine"], meta["version"]
        if (
            meta["attached"]
            or meta["mode"] != "mtp"
            or meta["phases"][phase] != "complete"
        ):
            raise ValueError(run)
        if (
            engine == "halogen"
            and meta["options"].get("HALOGEN_DF2_FILE", "none") == "none"
        ):
            raise ValueError("Missing mixed drafter")
        profile = profiles.setdefault(
            version, {"engine": engine, "version": version, "runs": {}}
        )
        if phase in profile or engine != profile["engine"]:
            raise ValueError(f"duplicate or mismatched run: {run}")
        profile["runs"][phase] = run
        path = root / phase
        if phase == "speed":
            profile["speed"] = speed(path, meta["speed_protocol"].get("short", False))
        elif phase == "waves":
            profile["waves"] = waves(path)
        elif phase == "agents":
            profile["agents"], hashes[version] = agents(path)
        else:
            raise ValueError(run)
    if set(profiles) != {"0.34.2", "0.34.3", "0.23.10"}:
        raise ValueError("unexpected releases")
    for version, p in profiles.items():
        required = (
            {"speed", "waves"} if version == "0.23.10" else {"speed", "waves", "agents"}
        )
        if set(p["runs"]) != required or p["speed"]["repeats"] != (
            1 if version == "0.34.2" else 3
        ):
            raise ValueError(f"{version}: unexpected phases or repeat count")
    old, new = hashes["0.34.2"], hashes["0.34.3"]
    return {
        "profiles": [profiles[v] for v in ("0.34.2", "0.34.3", "0.23.10")],
        "matches": sum(old[k] == new[k] for k in old),
    }


def series(values):
    return " / ".join(f"{n:.2f}" for n in values)


def report(folder):
    data = analyze(folder)
    (folder / "latency.json").write_text(json.dumps(data, indent=2) + "\n")
    lines = [
        "# Qwen4 release follow-up",
        "",
        "[Release analysis and reproduction](method.md) · [Run manifest](runs.json) · [Dashboard data](latency.json)",
        "",
        "## Four concurrent agents",
        "",
        "| libosmos | Wall s | TTFT p50 / p95 / p99 s | Turn p50 / p95 / p99 s | Reuse | Peak | KV tokens | Output |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for p in data["profiles"]:
        if "agents" in p:
            a = p["agents"]
            lines.append(
                f"| [{p['version']}](../../{p['runs']['agents']}/agents/turns.json) | {a['wall']:.1f} | {series(a['ttft'])} | {series(a['done'])} | {a['reused']}/28 | {a['peak']}/4 | {a['pool']} | {a['output']} |"
            )
    lines.extend(
        [
            "",
            f"Matching answer hashes on {data['matches']}/32 turns. Percentiles use the upstream rounded index over 32 turns, so p99 is the maximum. Reuse counts follow-ups reporting any reused tokens. Wall time includes simulated tool waits.",
            "",
            "## Independent concurrent requests",
            "",
            "| Profile | Clients | Peak | Decode | End-to-end | TTFT p50 / p95 / p99 s | Output | Cached / unknown requests |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for p in data["profiles"]:
        for g in p["waves"]:
            lines.append(
                f"| [{p['engine']} {p['version']}](../../{p['runs']['waves']}/waves/waves.jsonl) | {g['concurrency']} | {g['min_peak_overlap']} | {g['decode']:.1f} | {g['end_to_end']:.1f} | {series(g['ttft'])} | {g['output']} | {g['cached_requests']} / {g['cache_unreported']} |"
            )
    lines.extend(
        [
            "",
            "Rates are aggregate tokens/s. Peak is the minimum peak overlap across waves. Each level has eight requests except C16 with sixteen. Tail values describe these small samples.",
            "",
            "## Cold single requests",
            "",
            "| Profile | Launches | Fixture | Input | Prefill | Decode |",
            "|---|---:|---|---:|---:|---:|",
        ]
    )
    for p in data["profiles"]:
        for c in p["speed"]["cases"]:
            lines.append(
                f"| [{p['engine']} {p['version']}](../../{p['runs']['speed']}/speed/speed.jsonl) | {p['speed']['repeats']} | {c['case']} | {c['inputs']} | {c['prefill']:.1f} | {c['decode']:.1f} |"
            )
    lines.extend(
        [
            "",
            "Median client tokens/s by fixture, 128 generated tokens and zero reported cache hits per request. Halogen uses HT4 mixed drafting on raw prompts. libosmos uses FP8 inline MTP with chat formatting. No new KLD measurements.",
        ]
    )
    (folder / "report.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    report(Path(sys.argv[1]))
