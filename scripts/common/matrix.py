"""Build the single-request table from explicit, matched run IDs."""

import argparse
import json
from pathlib import Path
from statistics import median

from benchmark import cached_tokens, rows

CASES = ["prose_4k", "code_4k", "prose_32k", "code_32k", "prose_128k", "code_128k"]
TOKENS = [3669, 5079, 31269, 43441, 126126, 175533]
TEACHER = "abef1b4041afcdddb618b371c602bee79d9242696fec30c36250977150e1353a"


def load(path):
    return json.loads(path.read_text())


def require(ok, path):
    if not ok:
        raise ValueError(f"Incomplete or inconsistent evidence in {path}")


def speed(path, engine, *, input_counts=None):
    raw = rows(path / "speed.jsonl")
    cases = load(path / "summary.json")
    require(
        len(rows(path / "warmup.jsonl")) == 3 and len(raw) == 18 and len(cases) == 6,
        path,
    )
    overhead = {"fastasfuck": 29, "libosmos": 40}.get(engine, 0)
    if (
        engine == "fastasfuck"
        and input_counts is None
        and load(path.parent / "run.json")["version"] == "2.3.2"
    ):
        overhead = 40
    if input_counts is None:
        input_counts = [n + overhead for n in TOKENS]
    for i, (name, n) in enumerate(zip(CASES, input_counts, strict=True)):
        samples = raw[i::6]
        item = cases[i]
        require(
            item["case"] == name and item["timing"] == "client" and item["runs"] == 3,
            path,
        )
        for rep, r in enumerate(samples, 1):
            require(
                r["case"] == name
                and r["repeat"] == rep
                and r["input_tokens"] == n
                and r["output_tokens"] == 128
                and cached_tokens(r) in (None, 0),
                path,
            )
        for metric in ("decode_tps", "prefill_tps"):
            lo, mid, hi = sorted(r[metric] for r in samples)
            require(item[metric] == mid and item[metric + "_range"] == [lo, hi], path)
        require(item["text_match"] == (len({r["text"] for r in samples}) == 1), path)
        item["input_tokens"] = n
    return {
        "cases": cases,
        "decode": median(c["decode_tps"] for c in cases),
        "prefill": median(c["prefill_tps"] for c in cases),
        "zero": sum(cached_tokens(r) == 0 for r in raw),
    }


def quality(path, engine):
    scores = load(path / "scores.json")
    if engine in ("fastasfuck", "superroc"):
        k = 5 if engine == "superroc" else 20
        s = scores["symmetric_topk"][-1]
        cov = load(path / "coverage.json")[engine]
        require(
            scores["teacher"] == "data/bf16/kld-bf16-raw.jsonl"
            and s["topk"] == k
            and s["symmetric"]
            and s["positions"] == cov["matched"] == 1179
            and cov["errors"] == 0
            and cov["usable"] == 1180,
            path,
        )
        protocol = f"v1 top-{k}"
    else:
        s = scores["scores"][engine]
        require(
            scores["teacher"] == TEACHER
            and s["positions"] == 10240
            and s["windows"] == 20,
            path,
        )
        protocol = "v2"
    return dict(
        protocol=protocol, **{k: s[k] for k in ("mean", "ci95", "top1", "positions")}
    )


def assemble(entry):
    engine = entry["engine"]
    a, b = [Path("results", engine, entry[k]) for k in ("speed", "kld")]
    sa, kb = [load(p / "run.json") for p in (a, b)]
    require(
        sa["engine"] == kb["engine"] == engine
        and sa["version"] == kb["version"]
        and not sa["attached"]
        and sa["phases"]["speed"] == "complete"
        and kb["phases"]["kld"] == "complete",
        entry,
    )
    for key in ("QUANT", "KV", "FAF_CONFIG"):
        require(sa["options"].get(key) == kb["options"].get(key), entry)
    if engine == "loom":

        def package(meta):
            name = Path(meta["options"].get("LOOM_MODEL", "crown")).name
            return "crown" if name.endswith("Ciru-CROWN") else name

        require(package(sa) == package(kb), entry)
    if engine in ("superroc", "fastasfuck"):
        require(sa["mode"] == kb["mode"], entry)
    return dict(
        **entry,
        version=sa["version"],
        mode=sa["mode"],
        quality_mode=kb["mode"],
        rates=speed(a / "speed", engine),
        quality=quality(b / "kld", engine),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--supplement",
        action="store_true",
        help="Report a separate set of profiles outside the original concurrency selection",
    )
    args = parser.parse_args()
    folder = args.directory
    entries = load(folder / "runs.json")
    require(len({e["name"] for e in entries}) == len(entries) > 0, folder)
    table = sorted(map(assemble, entries), key=lambda r: -r["rates"]["decode"])
    (folder / "matrix.json").write_text(
        json.dumps(table, indent=2, ensure_ascii=False) + "\n"
    )
    lines = [
        "# Single-request speed and matching KLD",
        "",
        "Each rate is the median of six prompt medians. Each prompt ran once on each of three fresh servers after warm-up, with one request in flight and 128 generated tokens. "
        + (
            "This supplement ranks the remaining profiles separately. The original concurrency selection stays fixed."
            if args.supplement
            else "The top ten rows form the shortlist for later concurrency tests."
        )
        + " No concurrent rates enter this ranking.",
        "",
        "The [machine-readable table](matrix.json) includes individual rates, ranges, input lengths, cache coverage and quality intervals. Each quality link identifies the measured target. Modes sharing an AR capture use its target score. V2 uses 10,240 positions. V1 top-5 and top-20 are separate lower bounds over 1,179 positions. Compare KL only within a protocol.",
        "",
        "| Rank | Profile | Build | Decode tok/s | Prefill tok/s | Zero cache | KL (nats) | Top-1 | Quality |",
        "|---:|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for i, r in enumerate(table, 1):
        s, q = r["rates"], r["quality"]
        base = "../../" + r["engine"] + "/"
        lines.append(
            f"| {i} | [{r['name']}]({base}{r['speed']}/speed/summary.json) | {r['version']} | {s['decode']:.1f} | {s['prefill']:.1f} | {s['zero']}/18 | {q['mean']:.6f} | {q['top1']:.2%} | [{q['protocol']} {r['quality_mode']}]({base}{r['kld']}/kld/scores.json) |"
        )
    (folder / "report.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
