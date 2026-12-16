"""Collect and score one Loom next-token distribution per saved prefix."""

import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/common"))
import kld_ref


def run(*args, **kw):
    subprocess.run(args, cwd=ROOT, check=True, **kw)


def validate(log, corpus, raw):
    traces = [
        line.split() for line in log.read_text().splitlines() if line[:1].isdigit()
    ]
    rows = kld_ref.load_corpus(raw)
    if len(traces) != len(corpus) or len(rows) != len(corpus):
        raise ValueError(
            f"expected {len(corpus)} rows, got {len(traces)} traces and {len(rows)} distributions"
        )
    seen = set()
    for i, (trace, prefix, row) in enumerate(zip(traces, corpus, rows)):
        idx, count, _, _token, best, _ = trace
        key = tuple(row[k] for k in ("w", "p", "off"))
        if (
            int(idx) != i
            or int(count) != len(prefix["ids"])
            or key in seen
            or key != tuple(prefix[k] for k in ("w", "p", "off"))
            or row["ids"][0] != int(best)
        ):
            raise ValueError(f"row {i}: inconsistent trace or key {key}")
        seen.add(key)
    run(sys.executable, "scripts/common/kld_ref.py", "check", raw)


def capture(src, out, ids, preset, mode, binary):
    log = out / "capture.log"
    with tempfile.TemporaryDirectory() as work:
        pkg = src
        width = 248320
        if (src / "program/head.loom").exists():
            pkg = Path(work) / "pkg"
            width = 248077
            run(
                sys.executable,
                "scripts/loom/patch.py",
                src,
                pkg,
                preset,
                mode,
            )
            (pkg / "parameter").mkdir()
        elif mode != "ar":
            raise ValueError("generated packages only support undrafted logit rows")
        (out / "card.json").write_bytes((pkg / "model.json").read_bytes())
        with (out / "hashes.txt").open("w") as f:
            run(
                "sha256sum",
                *sorted(src.glob("model.json*")),
                *sorted((src / "parameter").glob("*.gguf")),
                stdout=f,
            )
        with ids.open() as inp, log.open("w") as trace:
            run(
                "bash",
                "scripts/loom/run.sh",
                binary.resolve(),
                pkg,
                src / "parameter",
                out / "rows",
                preset,
                str(width),
                stdin=inp,
                stderr=trace,
            )
    return log


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("preset")
    parser.add_argument("name")
    parser.add_argument("out", type=Path)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, default=kld_ref.CORPUS)
    parser.add_argument("--limit", type=int)
    parser.add_argument(
        "--mode", choices=("ar", "mtp", "dflash2", "auto"), default="ar"
    )
    args = parser.parse_args()
    src = args.model.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True)
    corpus = kld_ref.load_corpus(args.corpus)
    if (
        hashlib.sha256(args.corpus.read_bytes()).hexdigest()
        != "099b64e51e802fa65799a7d0e15be6a5f764111460313a03e1fb6f061356e5fc"
    ):
        parser.error("expected the canonical quality.jsonl")
    if args.limit is not None:
        if not 0 < args.limit <= len(corpus):
            parser.error("invalid pilot size")
        corpus = corpus[: args.limit]
    tok = kld_ref.load_tokenizer(src / "tokenizer.json")
    if tok.get_vocab() != kld_ref.load_tokenizer().get_vocab():
        raise ValueError("incompatible tokenizer")
    ids = out / "ids.txt"
    with ids.open("w") as f:
        for i, row in enumerate(corpus):
            if tok.encode(row["prompt"], add_special_tokens=False).ids != row["ids"]:
                raise ValueError(f"prefix {i} token mismatch")
            print(i, len(row["ids"]), *row["ids"], file=f)
    log = capture(src, out, ids, args.preset, args.mode, args.binary)
    raw = out / "raw.jsonl"
    run(
        sys.executable,
        "scripts/common/kld_ref.py",
        "mbufo-rows",
        "--dir",
        out / "rows",
        "--limit",
        str(len(corpus)),
        "--corpus",
        args.corpus.resolve(),
        "--name",
        args.name,
        "--shape",
        "loom-target",
        "--out",
        raw,
        "--overwrite",
    )
    validate(log, corpus, raw)
    with (out / "scores.txt").open("w") as f:
        run(
            sys.executable,
            "scripts/common/score_kld.py",
            "--student",
            f"{args.name}={raw}",
            "--json-out",
            out / "scores.json",
            stdout=f,
        )


if __name__ == "__main__":
    main()
