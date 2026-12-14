"""Pass the baseline log directory as the sole argument from the repository root."""

import csv
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, "scripts/common")
from score_kld import load_rows, paired_delta_vs_floor, score_student
from scores import score

D = Path(__file__).resolve().parent
UPDATE = sys.argv[1:] == ["--update"]
if len(sys.argv) != 2:
    raise SystemExit(
        "Pass --update for the in-repository comparison or provide the earlier log directory"
    )
L = Path(".") if UPDATE else Path(sys.argv[1])
U = L / "update-20261213"
R = L / "rerun-20261210"
M = L / "loom-kld-20261212"
K = L / "kld-every-engine-20261212"


def read(p):
    return (
        [json.loads(r) for r in p.read_text().splitlines() if r.strip()]
        if p and p.is_file()
        else []
    )


def baseline(k, e, m):
    base = U / k
    s, w, q = (
        base / "speed/speed.jsonl",
        base / "waves/scores.jsonl",
        base / "kld/raw.jsonl",
    )
    if e == "gufo":
        s, q = base / "single/speed.jsonl", base / "single/raw.jsonl"
    if e == "crucible":
        s = base / "speed"
    if e == "halogen":
        if "chunk" in k:
            q = U / "halogen-kld" / f"kld-{k}-raw.jsonl"
        else:
            s = U / f"halogen-{m}/speed/speed.jsonl"
            w = (
                U
                / (f"halogen-{m}" if "-8-" in k else f"halogen-16-{m}")
                / "waves/scores.jsonl"
            )
    if e == "mbufo":
        q = U / (k + "-ar") / "dump/raw.jsonl"
    if e == "libstrix":
        a = k.removeprefix("libstrix-")
        s = None
        w = L / "libstrix-resident-20261212/0.3.3" / a / "scores.jsonl"
        q = U / "libstrix" / a / "raw.jsonl"
    if e == "loom":
        s = M / "speed" / k / "results.jsonl"
        w = M / "speed/concurrency.jsonl"
        if k.startswith("v60-"):
            s = L / "ciru-20261209-v60" / ("suite-" + m.removesuffix("2") + ".jsonl")
            w = (
                L
                / "c8c16-20261209"
                / (
                    "ciru-v60-"
                    + ("DFlash2" if m == "dflash2" else m.upper())
                    + "-ABCDEFG.jsonl"
                )
            )
        q = M / (k.removesuffix("-ar") + "-raw.jsonl")
    if e == "paoai":
        s = L / f"{k.replace('paoai', 'paoai-qwen4')}-20261205.jsonl"
        w = L / f"c24-{k}.jsonl"
        q = L / "kld-20261209" / f"kld-{k.rsplit('-', 1)[0]}-raw.jsonl"
    if e == "libosmos":
        s = R / f"libosmos-0281/suite-{m}.jsonl"
        w = R / f"libosmos-0281/c24-{m}.jsonl"
        q = K / "kld-osmos-fp8-raw.jsonl"
    if e == "fastasfuck":
        s = R / f"faf-180/{m}-speed.jsonl"
        w = R / f"faf-180/c24-faf-1.8.0-{m}.jsonl"
        q = K / "kld-faf-raw.jsonl"
    if e == "llama.cpp":
        a = k.split("-")[1] + ("-none" if m == "ar" else "-draft-mtp")
        s = R / f"llamacpp-vanilla/{a}-speed.jsonl"
        w = R / f"llamacpp-vanilla/c24-llamacpp-1.1.1-{a}.jsonl"
        q = None
    return s, w, q


def single(p):
    if not p:
        return {}
    if p.is_dir():
        out = {}
        for f in sorted(p.glob("*.out")):
            match = re.search(
                r"prefill (\d+) tok in .*?\(([\d.]+) tok/s\), decode (\d+) tok in .*?\(([\d.]+) tok/s\)",
                f.read_text(),
            )
            if match:
                n, pp, g, d = match.groups()
                out[f.stem.split("-")[-1]] = dict(
                    input=int(n),
                    prefill=float(pp),
                    output=int(g) + 1,
                    decode=float(d),
                    text_hash=hashlib.sha256(
                        f.read_bytes().splitlines()[0].strip()
                    ).hexdigest(),
                )
        return out
    out = {}
    for r in read(p):
        a = r.get("result", r)
        t = a.get("timings") or {}
        u = a.get("usage") or {}
        n = (
            a.get("input_tokens")
            or u.get("prompt_tokens")
            or t.get("prompt_n")
            or r.get("expected_tokens")
        )
        o = a.get("output_tokens") or u.get("completion_tokens") or t.get("predicted_n")
        d = a.get("decode_tps") or t.get("predicted_per_second")
        pp = a.get("prefill_tps") or t.get("prompt_per_second")
        if a.get("decode_wall"):
            d = (o - 1) / a["decode_wall"]
            pp = r["expected_tokens"] / a["ttft"]
        out[r.get("case", r.get("name"))] = dict(
            input=n,
            output=o,
            decode=d,
            prefill=pp,
            text_hash=hashlib.sha256(text.encode()).hexdigest()
            if (text := a.get("content") or a.get("text") or a.get("gen"))
            and isinstance(text, str)
            else None,
            cached=a.get("cached", t.get("cache_n")),
        )
    return out


def waves(p, k, e):
    a = read(p)
    if a and "wave" in a[0]:
        a = list(score(p))
    if "ciru-v60-" in p.name:
        a += list(score(p.with_name(p.name.replace("-ABCDEFG", "-H"))))
    if p == M / "speed/concurrency.jsonl":
        a = [r for r in a if r["engine"] + "-" + r["mode"] == "loom-" + k]
    if e == "mbufo" and k.endswith("-ar") and U in p.parents:
        extra = read(p.parents[1] / "queued/scores.jsonl")
        if extra:
            a = [r for r in a if r["concurrency"] != 16] + [
                r for r in extra if r["concurrency"] == 16
            ]
    return {r["concurrency"]: r for r in a}


def pair(a, b, fields):
    z = {}
    for f in fields.split():
        x, y = a.get(f), b.get(f)
        z["old_" + f] = x
        z["new_" + f] = y
        if f in ("prefill", "decode", "end_to_end", "median_ttft", "tok_s"):
            z[f + "_pct"] = 100 * (y / x - 1) if x and y else None
    return z


teacher = load_rows("data/bf16/kld-bf16-raw.jsonl")[1]


def quality(a, b):
    old = load_rows(a)[1] if a and a.is_file() else {}
    new = load_rows(b)[1]
    full = score_student(teacher, new)
    z = {
        "usable": len(new),
        "full_n": full["positions"],
        "full_kl": full["mean"],
        "full_top1": full["top1"],
        "full_flips": full["decided_flips"],
    }
    shared = teacher.keys() & old.keys() & new.keys()
    if shared:
        ref = {i: teacher[i] for i in sorted(shared)}
        x, y = [score_student(ref, r) for r in (old, new)]
        z.update(pair(x, y, "mean top1 decided_flips decided_total p95"))
        z.update(
            paired=len(shared),
            delta=y["mean"] - x["mean"],
            same_gen=sum(old[i].get("gen") == new[i].get("gen") for i in shared),
            same_dist=sum(old[i]["dist"] == new[i]["dist"] for i in shared),
        )
        delta = paired_delta_vs_floor(y, x)
        z["ci_low"], z["ci_high"] = delta["delta_ci95"]
    return z


def collect(updated=False):
    jobs = {}
    for line in (D / "progress").read_text().splitlines():
        _, label, state, path, *_ = line.split()
        if state not in ["ok", "failed"]:
            continue
        p = Path(path)
        if not (p / "run.json").is_file():
            continue
        meta = json.loads((p / "run.json").read_text())
        e, m = meta["engine"], meta["mode"]
        k = re.sub(r"-(retry\d*|repeat|fix\d*)$", "", label)
        if k.endswith("-new") != updated:
            continue
        k = k.removesuffix("-new")
        k = re.sub(r"-(speed|waves|kld)$", "", k)
        if k == "crucible-full":
            k = "crucible-mtp-fullhead"
        if e == "loom" and not k.endswith(("-" + m, "-needle", "-check")):
            k += "-" + m
        for phase, status in meta["phases"].items():
            if status == "complete" or (p / phase / "validated").is_file():
                jobs[k, phase] = (e, m, p / phase)
    return jobs


def main():
    output = {name: [] for name in ("speed", "waves", "quality", "spec", "retrieval")}
    previous = collect()
    for (k, phase), (e, m, p) in collect(UPDATE).items():
        lookup = k.removesuffix("-check")
        s, w, q = baseline(lookup, e, m)
        if UPDATE:
            prior = previous[lookup, phase][2]
            s = prior if e == "crucible" else prior / "speed.jsonl"
            w = prior / "scores.jsonl"
            q = prior / "raw.jsonl"

        def add(kind, key, old, new, z):
            output[kind].append(
                dict(
                    engine=e,
                    configuration=key,
                    **z,
                    baseline=str(old.relative_to(L)) if old and old.exists() else "",
                    current=str(new),
                )
            )

        if phase == "needle":
            key = k.removesuffix("-needle")
            old = U / key / "needle/needle.json"
            if e == "paoai":
                old = L / ("paoai-qwen4-" + k.split("-")[1] + "-needle-20261205.jsonl")
            if e == "libosmos":
                old = L / "osmos-20261209/needle-ar.jsonl"
            if e == "fastasfuck":
                old = L / "fastasfuck-qwen4-needle-20261206.jsonl"
            if e in ("loom", "mbufo"):
                old = None

            if UPDATE:
                old = prior / "needle.json"

            def load_needle(f):
                if not f:
                    return {}
                rec = read(f)[0] if f.suffix == ".jsonl" else json.loads(f.read_text())
                info = rec.get("timings") or {}
                text = (rec.get("text") or rec.get("gen") or "").strip()
                duration = (
                    rec.get("prefill_s")
                    or (info.get("prompt_ms") or 0) / 1000
                    or rec.get("first_s")
                )
                if e == "crucible" and not duration:
                    duration = float(
                        re.search(
                            r"prefill [0-9]+ tok in ([.0-9]+)",
                            f.with_suffix(".out").read_text(),
                        )[1]
                    )
                n = info.get("prompt_n") or rec.get("expected") or 1048032
                return dict(
                    input=n,
                    found="ORCHID-31415" in text,
                    exact=text == "ORCHID-31415",
                    seconds=duration,
                    prefill=n / duration if duration else None,
                )

            f = p / "needle.json"
            add(
                "retrieval",
                key,
                old,
                f,
                pair(
                    load_needle(old),
                    load_needle(f),
                    "input found exact seconds prefill",
                ),
            )
        if phase == "speed":
            old = single(s)
            for c, r in single(p if e == "crucible" else p / "speed.jsonl").items():
                add(
                    "speed",
                    k,
                    s,
                    p,
                    dict(
                        case=c,
                        text_match=(old[c]["text_hash"] == r["text_hash"])
                        if old.get(c, {}).get("text_hash") and r.get("text_hash")
                        else None,
                        **pair(old.get(c, {}), r, "input output decode prefill cached"),
                    ),
                )
        if phase == "waves":
            old = waves(w, k, e)
            for c, r in waves(p / "scores.jsonl", k, e).items():
                add(
                    "waves",
                    k,
                    w,
                    p,
                    dict(
                        concurrency=c,
                        **pair(
                            old.get(c, {}),
                            r,
                            "decode end_to_end median_ttft min_peak_overlap output",
                        ),
                    ),
                )
            if e == "libstrix":
                f = w.with_name("spec-speed.jsonl")
                old = {r["n"]: r for r in read(f)}
                for r in read(p / "spec-speed.jsonl"):
                    add(
                        "spec",
                        k,
                        f,
                        p,
                        dict(
                            concurrency=r["n"],
                            **pair(
                                old.get(r["n"], {}), r, "tok_s ttft_ms_median tokens"
                            ),
                        ),
                    )
        if phase == "kld":
            for f in sorted(p.rglob("*raw.jsonl")):
                name = f.name[4:-10] if e == "halogen" else k
                if not UPDATE:
                    q = baseline(name, e, m)[2]
                add("quality", name, q, f, quality(q, f))
    for kind, a in output.items():
        if not a:
            continue
        with (D / (("update-" if UPDATE else "") + kind + ".csv")).open("w") as f:
            writer = csv.DictWriter(
                f,
                lineterminator="\n",
                fieldnames=dict.fromkeys(i for r in a for i in r),
            )
            writer.writeheader()
            writer.writerows(a)
        print(kind, len(a))


if __name__ == "__main__":
    main()
