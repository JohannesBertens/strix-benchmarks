#!/usr/bin/env python3
"""Whole-vocabulary logits / log-probability files -> top-K + tail JSONL for KLD scoring.

The engines whose HTTP API refuses `logprobs` (libosmos, Halogen, MBufo, plus llama.cpp's offline
`.kld` dump) each write whole-vocabulary distributions in a different binary format
(docs/research/2026-12-11-kld-for-every-engine.md). Each format gets a subcommand here that turns
one scored position into the canonical record shape read by `scripts/common/score_kld.py` and
`scripts/common/score_kld.py`:

    {"w", "p", "off", "name", "shape", "gen": <argmax decoded>,
     "dist": {token: logprob, ... top K ...}, "tail_mass": 1 - sum(exp(dist.values())),
     "ids": [token_id, ...]}

Subcommands:
  osmosref      libosmos `q4x_kld` / `ekld` / `llama_ref` REF_OUT= binary (24-byte header
                "osmosref" + u32 vocab, n, step, rows + rows x vocab F32 log-probabilities).
                Values are already log-probabilities (never re-softmaxed).
  halogen-rows  `halogen-tools-<model> ppl --rows-out ROWS.bin --rows LO-HI` (headerless
                (HI - LO) x vocab F32 logits, vocab=248,320). Log-softmaxed in float64 here.
                Note off-by-one: a run on n ids materialises only rows 0..n-2 (row i predicts
                ids[i+1]), so pass prefix + [1 dummy token] with `--rows (len-1)-len`.
  mbufo-rows    `mbufo bench --dump-logits` binary (32-byte header "mbuflgt1" + u32 vocab,
                u32 rows, u64 reserved0, u64 reserved1 + rows x vocab F32 logits).
                Log-softmaxed in float64 here. Supports single `--bin` or batch `--dir`.
  kld           llama.cpp `llama-perplexity --kl-divergence-base` binary (chunks of
                int32 n_vocab, int32 n_tokens, then n_vocab * n_tokens F32 logits).
                Log-softmaxed in float64 here. UNTESTED against a real llama.cpp .kld file.
  check         Validate existing top-K + tail JSONL file(s), asserting every row has
                |sum(exp(dist)) + tail_mass - 1| <= 1e-3 (also available as top-level `--check`).

Token-key and tail_mass convention:
  Token strings are decoded with the Qwen4 tokenizer (`tok.decode([id])`, matching `bench_kld.py`'s
  `dist()`). Ids >= tokenizer vocab (GGUF padding) or undecodable byte tokens key as `<id:N>`.
  When multiple top-K token ids decode to the same string (e.g. special tokens -> "" or byte
  fragments -> U+FFFD), the highest log-probability entry is kept in `dist` (matching `dist()`).
  `tail_mass` is derived from the deduplicated `dist`: `max(0.0, 1.0 - fsum(exp(dist.values())))`,
  so `sum(exp(dist)) + tail_mass` is consistent with `dist` and within 1e-3 of 1.0 on every row
  (enforced by `--check`, default on).

  Stdlib + `tokenizers` only (runs under `.venv`, which has no numpy).
"""

import argparse
import heapq
import json
import math
import struct
import sys
from array import array
from pathlib import Path

CORPUS = Path("data/quality.jsonl")
TOKENIZER = Path("data/tokenizer.json")
OSMOSREF_MAGIC = b"osmosref"
OSMOSREF_HEAD = struct.Struct("<8sIIII")  # magic, vocab, n, step, rows
MBUFLGT1_MAGIC = b"mbuflgt1"
MBUFLGT1_HEAD = struct.Struct(
    "<8sIIQQ"
)  # 32-byte header: magic, vocab, rows, reserved0, reserved1
KLD_CHUNK_HEAD = struct.Struct(
    "<ii"
)  # llama.cpp --kl-divergence-base chunk header: int32 n_vocab, int32 n_tokens
HALOGEN_VOCAB = 248320  # lm_head.weight's rows in qwen4-35b-a3b-ht4.hgn: the tokenizer's 248,077 and the padding after
MASS_TOL_DEFAULT = 1e-3


def load_corpus(path=CORPUS):
    return [json.loads(l) for l in Path(path).open() if l.strip()]


def load_tokenizer(path=TOKENIZER):
    from tokenizers import Tokenizer

    return Tokenizer.from_file(str(path))


def read_osmosref(path):
    """(header dict, [rows] x vocab float32 arrays) of an osmosref file; fails loudly on a truncated or foreign file."""
    size = Path(path).stat().st_size
    with open(path, "rb") as f:
        magic, vocab, n, step, rows = OSMOSREF_HEAD.unpack(f.read(OSMOSREF_HEAD.size))
    if magic != OSMOSREF_MAGIC:
        sys.exit(f"{path}: not an osmosref file (magic {magic!r})")
    if size != OSMOSREF_HEAD.size + rows * vocab * 4:
        sys.exit(
            f"{path}: {size} bytes, where an osmosref of vocab {vocab} x rows {rows} is "
            f"{OSMOSREF_HEAD.size + rows * vocab * 4}"
        )
    out = []
    with open(path, "rb") as f:
        f.seek(OSMOSREF_HEAD.size)
        for _ in range(rows):
            a = array("f")
            a.fromfile(f, vocab)  # raises EOFError on a short read
            if sys.byteorder != "little":
                a.byteswap()
            out.append(a)
    return {"vocab": vocab, "n": n, "step": step, "rows": rows}, out


def read_halogen_rows(path, vocab=HALOGEN_VOCAB):
    """[rows] x vocab float32 logits of a halogen-tools ppl --rows-out file: no header, a row `vocab` F32s, the first
    position of --rows LO-HI first. Fails loudly on a size that is not whole rows (a header would show as one)."""
    size = Path(path).stat().st_size
    if size % (vocab * 4):
        sys.exit(
            f"{path}: {size} bytes is not whole rows of {vocab} F32 ({vocab * 4} bytes): a header, or another "
            f"vocabulary (the size is {size / (vocab * 4):.6f} rows)"
        )
    out = []
    with open(path, "rb") as f:
        for _ in range(size // (vocab * 4)):
            a = array("f")
            a.fromfile(f, vocab)  # raises EOFError on a short read
            if sys.byteorder != "little":
                a.byteswap()
            out.append(a)
    return out


def read_mbufo_rows(path):
    """(header dict, [rows] x vocab float32 logits) of an mbufo bench --dump-logits file (mbuflgt1: 32-byte header
    then rows x vocab little-endian F32 logits). Fails loudly on bad magic or size mismatch."""
    size = Path(path).stat().st_size
    if size < MBUFLGT1_HEAD.size:
        sys.exit(
            f"{path}: {size} bytes is smaller than the {MBUFLGT1_HEAD.size}-byte mbuflgt1 header"
        )
    with open(path, "rb") as f:
        magic, vocab, rows, reserved0, reserved1 = MBUFLGT1_HEAD.unpack(
            f.read(MBUFLGT1_HEAD.size)
        )
    if magic != MBUFLGT1_MAGIC:
        sys.exit(f"{path}: not an mbuflgt1 file (magic {magic!r})")
    expected = MBUFLGT1_HEAD.size + rows * vocab * 4
    if size != expected:
        sys.exit(
            f"{path}: {size} bytes, where an mbuflgt1 of vocab {vocab} x rows {rows} is {expected}"
        )
    out = []
    with open(path, "rb") as f:
        f.seek(MBUFLGT1_HEAD.size)
        for _ in range(rows):
            a = array("f")
            a.fromfile(f, vocab)
            if sys.byteorder != "little":
                a.byteswap()
            out.append(a)
    return {
        "vocab": vocab,
        "rows": rows,
        "reserved0": reserved0,
        "reserved1": reserved1,
    }, out


def inspect_kld(path):
    """Scan chunk headers of a llama.cpp `--kl-divergence-base` `.kld` file without loading logits into RAM.

    Format: repeated chunks of (int32 n_vocab, int32 n_tokens, then n_vocab * n_tokens little-endian float32 logits).
    Returns {'vocab': n_vocab, 'total_rows': int, 'chunks': [{'chunk': i, 'vocab': v, 'n_tokens': n, 'data_offset': off}, ...]}.
    Fails loudly on empty, truncated, or malformed files.
    """
    p = Path(path)
    size = p.stat().st_size
    if size == 0:
        sys.exit(f"{path}: empty .kld file")
    chunks = []
    vocab = None
    total_rows = 0
    with open(p, "rb") as f:
        pos = 0
        idx = 0
        while pos < size:
            if size - pos < KLD_CHUNK_HEAD.size:
                sys.exit(
                    f"{path}: truncated chunk {idx} header at byte {pos} (file size {size})"
                )
            n_vocab, n_tokens = KLD_CHUNK_HEAD.unpack(f.read(KLD_CHUNK_HEAD.size))
            if n_vocab <= 0 or n_tokens <= 0:
                sys.exit(
                    f"{path}: chunk {idx} has invalid header n_vocab={n_vocab}, n_tokens={n_tokens}"
                )
            if vocab is None:
                vocab = n_vocab
            elif n_vocab != vocab:
                sys.exit(
                    f"{path}: chunk {idx} n_vocab={n_vocab} disagrees with chunk 0 n_vocab={vocab}"
                )
            data_offset = pos + KLD_CHUNK_HEAD.size
            payload_bytes = n_vocab * n_tokens * 4
            if data_offset + payload_bytes > size:
                sys.exit(
                    f"{path}: chunk {idx} needs {payload_bytes} bytes at offset {data_offset}, "
                    f"exceeding file size {size}"
                )
            chunks.append(
                {
                    "chunk": idx,
                    "vocab": n_vocab,
                    "n_tokens": n_tokens,
                    "data_offset": data_offset,
                }
            )
            total_rows += n_tokens
            pos = data_offset + payload_bytes
            f.seek(pos)
            idx += 1
    return {"vocab": vocab, "total_rows": total_rows, "chunks": chunks}


def read_kld_row(path, chunk=None, row=-1):
    """Read a single float32 logits row from a llama.cpp `.kld` file in O(n_vocab) memory.

    If `chunk` is None, `row` indexes globally across all chunks (negative indices allowed).
    If `chunk` is an integer, `row` indexes within that chunk (negative indices allowed for both).
    Returns (meta_dict, array('f') of length n_vocab).
    """
    info = inspect_kld(path)
    chunks = info["chunks"]
    vocab = info["vocab"]
    if chunk is not None:
        c_idx = chunk if chunk >= 0 else len(chunks) + chunk
        if not 0 <= c_idx < len(chunks):
            sys.exit(f"{path}: chunk {chunk} out of range (0..{len(chunks) - 1})")
        c = chunks[c_idx]
        r_idx = row if row >= 0 else c["n_tokens"] + row
        if not 0 <= r_idx < c["n_tokens"]:
            sys.exit(
                f"{path}: row {row} out of range for chunk {c_idx} (n_tokens={c['n_tokens']})"
            )
        global_row = sum(ch["n_tokens"] for ch in chunks[:c_idx]) + r_idx
    else:
        g = row if row >= 0 else info["total_rows"] + row
        if not 0 <= g < info["total_rows"]:
            sys.exit(
                f"{path}: global row {row} out of range (total_rows={info['total_rows']})"
            )
        global_row = g
        rem = g
        c_idx = 0
        for ch in chunks:
            if rem < ch["n_tokens"]:
                c = ch
                c_idx = ch["chunk"]
                r_idx = rem
                break
            rem -= ch["n_tokens"]
    byte_off = c["data_offset"] + r_idx * vocab * 4
    a = array("f")
    with open(path, "rb") as f:
        f.seek(byte_off)
        a.fromfile(f, vocab)
    if sys.byteorder != "little":
        a.byteswap()
    meta = {
        "vocab": vocab,
        "chunks": len(chunks),
        "total_rows": info["total_rows"],
        "chunk": c_idx,
        "chunk_n_tokens": c["n_tokens"],
        "row_in_chunk": r_idx,
        "global_row": global_row,
    }
    return meta, a


def check_record_mass(rec, tol=MASS_TOL_DEFAULT, label=""):
    """Assert finite logprobs and |sum(exp(dist)) + tail_mass - 1| <= tol on one record."""
    dist = rec.get("dist")
    if not isinstance(dist, dict) or not dist:
        raise ValueError(f"{label}: missing or empty dist")
    vals = list(dist.values())
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in vals):
        raise ValueError(f"{label}: non-finite logprob in dist")
    tm = rec.get("tail_mass")
    if not isinstance(tm, (int, float)) or not math.isfinite(tm):
        raise ValueError(f"{label}: missing or non-finite tail_mass ({tm!r})")
    dist_mass = math.fsum(math.exp(v) for v in vals)
    total = dist_mass + tm
    err = abs(total - 1.0)
    if err > tol:
        raise ValueError(
            f"{label}: sum(exp(dist)) + tail_mass = {total:.9f} "
            f"(dist_mass={dist_mass:.9f}, tail_mass={tm:.9f}, |err|={err:.6g} > {tol})"
        )
    return dist_mass, total, err


def check_jsonl(path, tol=MASS_TOL_DEFAULT):
    """Validate every record of a top-K + tail JSONL file against |sum(exp(dist)) + tail_mass - 1| <= tol."""
    p = Path(path)
    rows = 0
    failed = 0
    max_err = 0.0
    worst_key = None
    first_err = None
    with p.open("r", encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            if not line.strip():
                continue
            rows += 1
            rec = json.loads(line)
            key = (rec.get("w"), rec.get("p"), rec.get("off"))
            try:
                _, _, err = check_record_mass(
                    rec, tol=tol, label=f"{path}:{lineno} key={key}"
                )
            except ValueError as exc:
                failed += 1
                if first_err is None:
                    first_err = str(exc)
                dist = rec.get("dist") or {}
                tm = rec.get("tail_mass")
                if (
                    isinstance(dist, dict)
                    and isinstance(tm, (int, float))
                    and math.isfinite(tm)
                ):
                    err = abs(
                        math.fsum(
                            math.exp(v)
                            for v in dist.values()
                            if isinstance(v, (int, float)) and math.isfinite(v)
                        )
                        + tm
                        - 1.0
                    )
                    if err > max_err:
                        max_err = err
                        worst_key = list(key)
                continue
            if err > max_err:
                max_err = err
                worst_key = list(key)
    summary = {
        "path": str(path),
        "rows": rows,
        "tol": tol,
        "failed": failed,
        "max_abs_err": max_err,
        "worst_key": worst_key,
        "ok": failed == 0 and rows > 0,
    }
    if first_err is not None:
        summary["first_error"] = first_err
    return summary


def log_softmax_f64(logits):
    """the log-softmax of one whole-vocabulary row of float32 logits, in float64: each value widened once, the sum by
    math.fsum (halogen writes logits; an osmosref's log-probabilities are taken as they are)"""
    m = max(logits)
    ex = [math.exp(v - m) for v in logits]
    lse = math.log(math.fsum(ex))
    return [(v - m) - lse for v in logits]


def actual_first(tok, row):
    """bench_kld.py's `actual_first`: the corpus continuation's first token as a string (None where none)."""
    if not row.get("actual"):
        return None
    ids = tok.encode(row["actual"], add_special_tokens=False).ids[:1]
    return tok.decode(ids) if ids else None


def token_strings(tok, ids, tokenizer_vocab):
    """the keys for `ids` (tokenizers' decode); ids past the tokenizer's vocabulary (a GGUF's padding) as <id:N>."""
    out = []
    for i in ids:
        if i >= tokenizer_vocab:
            out.append(f"<id:{i}>")
            continue
        try:
            out.append(tok.decode([i]))
        except (
            Exception
        ):  # a byte row the tokenizer refuses: keyed by id rather than dropped
            out.append(f"<id:{i}>")
    return out


def row_to_record(lp, key, name, shape, tok, topk=200, tokenizer_vocab=None):
    """one whole-vocabulary log-probability row -> (the top-K + tail record, diagnostics) for position `key`
    (w, p, off). Ranking is by log-probability, the lower id first among equals (bench_log_softmax's argmax).

    Colliding decoded token strings keep the highest log-probability entry in `dist` (matching `bench_kld.py`'s
    `dist()`), and `tail_mass` is derived from the deduplicated `dist`: `max(0.0, 1.0 - fsum(exp(dist.values())))`,
    guaranteeing `sum(exp(dist)) + tail_mass` is within 1e-3 of 1.0 on every row.
    """
    if tokenizer_vocab is None:
        tokenizer_vocab = tok.get_vocab_size()
    vocab = len(lp)
    if not all(map(math.isfinite, lp)):
        bad = sum(1 for v in lp if not math.isfinite(v))
        raise ValueError(
            f"{vocab - bad} finite of {vocab} log-probabilities: {bad} NaN / inf"
        )
    k = min(topk, vocab)
    # the k largest (among equals the lower ids: heapq keeps what came first), in an exact order
    top_ids = heapq.nlargest(k, range(vocab), key=lp.__getitem__)
    top_ids.sort(key=lambda i: (-lp[i], i))
    top_lp = [lp[i] for i in top_ids]
    top_ids_mass = math.fsum(math.exp(v) for v in top_lp)
    dist, ids = {}, []
    collisions = 0
    for i, s, v in zip(top_ids, token_strings(tok, top_ids, tokenizer_vocab), top_lp):
        if s in dist:
            collisions += 1  # dist()'s rule: the higher log-probability stays (top_ids is descending)
            continue
        dist[s] = v
        ids.append(i)
    dist_mass = math.fsum(math.exp(v) for v in dist.values())
    tail_mass = max(0.0, 1.0 - dist_mass)
    argmax = lp.index(max(lp))  # the first maximum: the lowest id among equals
    w, p, off = key
    return {
        "w": w,
        "p": p,
        "off": off,
        "name": name,
        "shape": shape,
        "gen": token_strings(tok, [argmax], tokenizer_vocab)[0],
        "dist": dist,
        "tail_mass": tail_mass,
        "ids": ids,
    }, {
        "argmax_id": argmax,
        "vocab_mass": math.fsum(map(math.exp, lp)),
        "top_mass": dist_mass,
        "top_ids_mass": top_ids_mass,
        "dropped_collision_mass": max(0.0, top_ids_mass - dist_mass),
        "collisions": collisions,
        "max_logprob": top_lp[0],
        "kth_logprob": top_lp[-1],
    }


def _assert_checked_record(rec, info, label, tol=MASS_TOL_DEFAULT):
    """Run --check invariants on a freshly converted record (vocab mass and dist + tail_mass within tol of 1)."""
    if abs(info["vocab_mass"] - 1.0) > tol:
        sys.exit(
            f"{label}: vocab_mass={info['vocab_mass']:.9f} deviates from 1.0 by more than {tol}"
        )
    try:
        check_record_mass(rec, tol=tol, label=label)
    except ValueError as exc:
        sys.exit(str(exc))


def cmd_osmosref(a):
    tok = load_tokenizer(a.tokenizer)
    tokenizer_vocab = tok.get_vocab_size()
    head, lp = read_osmosref(a.ref)
    row = load_corpus(a.corpus)[a.index] if a.index is not None else None
    key = (
        (row["w"], row["p"], row["off"])
        if row
        else tuple(int(x) for x in a.key.split(","))
    )
    if row is not None and a.check:
        # the protocol: one invocation a corpus row, n = len(ids) + 1 (ids + any token), scored at the mask's last 1
        if head["rows"] != 1 or head["n"] != len(row["ids"]) + 1:
            sys.exit(
                f"{a.ref}: {head} but corpus row {a.index} has {len(row['ids'])} ids "
                f"(an osmosref of this protocol has n = ids + 1 and rows = 1)"
            )
    r = a.row if a.row >= 0 else head["rows"] + a.row
    if not 0 <= r < head["rows"]:
        sys.exit(f"{a.ref}: row {a.row} of {head['rows']}")
    rec, info = row_to_record(lp[r], key, a.name, a.shape, tok, a.topk, tokenizer_vocab)
    if a.check:
        _assert_checked_record(rec, info, f"{a.ref}[{r}]", tol=a.tol)
    if row is not None:
        first = actual_first(tok, row)
        if first is not None:
            rec["actual_first"] = first
    with open(a.out, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
    info.update(
        {
            "key": list(key),
            "ref": str(a.ref),
            "header": head,
            "row": r,
            "k": len(rec["dist"]),
        }
    )
    print(json.dumps(info), file=sys.stderr)
    return rec, info


def cmd_halogen_rows(a):
    tok = load_tokenizer(a.tokenizer)
    tokenizer_vocab = tok.get_vocab_size()
    logits = read_halogen_rows(a.rows, a.vocab)
    row = load_corpus(a.corpus)[a.index] if a.index is not None else None
    key = (
        (row["w"], row["p"], row["off"])
        if row
        else tuple(int(x) for x in a.key.split(","))
    )
    if row is not None and a.check:
        # the protocol: one invocation a corpus row, --rows (len - 1)-len: one row, the position after ALL of its ids
        if len(logits) != 1:
            sys.exit(
                f"{a.rows}: {len(logits)} logits rows, where this protocol writes 1 "
                f"(--rows {len(row['ids']) - 1}-{len(row['ids'])})"
            )
    r = a.row if a.row >= 0 else len(logits) + a.row
    if not 0 <= r < len(logits):
        sys.exit(f"{a.rows}: row {a.row} of {len(logits)}")
    rec, info = row_to_record(
        log_softmax_f64(logits[r]), key, a.name, a.shape, tok, a.topk, tokenizer_vocab
    )
    if a.check:
        _assert_checked_record(rec, info, f"{a.rows}[{r}]", tol=a.tol)
    if row is not None:
        first = actual_first(tok, row)
        if first is not None:
            rec["actual_first"] = first
    with open(a.out, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
    info.update(
        {
            "key": list(key),
            "rows_file": str(a.rows),
            "logits_rows_in_file": len(logits),
            "row": r,
            "vocab": a.vocab,
            "k": len(rec["dist"]),
        }
    )
    print(json.dumps(info), file=sys.stderr)
    return rec, info


def cmd_mbufo_rows(a):
    tok = load_tokenizer(a.tokenizer)
    tokenizer_vocab = tok.get_vocab_size()
    if a.dir is not None:
        corpus = load_corpus(a.corpus)
        n = min(len(corpus), a.limit) if a.limit is not None else len(corpus)
        out_path = Path(a.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        mode = "w" if a.overwrite else "a"
        total_collisions = 0
        min_vocab_mass = float("inf")
        max_vocab_mass = 0.0
        with out_path.open(mode, encoding="utf-8") as f:
            for idx in range(n):
                bin_path = Path(a.dir) / f"{idx}.bin"
                head, logits = read_mbufo_rows(bin_path)
                if a.check and head["rows"] != 1:
                    sys.exit(f"{bin_path}: {head} (expected rows=1)")
                r = a.row if a.row >= 0 else head["rows"] + a.row
                if not 0 <= r < head["rows"]:
                    sys.exit(f"{bin_path}: row {a.row} of {head['rows']}")
                row = corpus[idx]
                key = (row["w"], row["p"], row["off"])
                rec, info = row_to_record(
                    log_softmax_f64(logits[r]),
                    key,
                    a.name,
                    a.shape,
                    tok,
                    a.topk,
                    tokenizer_vocab,
                )
                if a.check:
                    _assert_checked_record(rec, info, f"{bin_path}[{r}]", tol=a.tol)
                first = actual_first(tok, row)
                if first is not None:
                    rec["actual_first"] = first
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                total_collisions += info["collisions"]
                min_vocab_mass = min(min_vocab_mass, info["vocab_mass"])
                max_vocab_mass = max(max_vocab_mass, info["vocab_mass"])
                if (idx + 1) % 100 == 0 or idx + 1 == n:
                    print(
                        json.dumps(
                            {
                                "converted": idx + 1,
                                "of": n,
                                "last_key": list(key),
                                "argmax_id": info["argmax_id"],
                                "vocab": head["vocab"],
                                "total_collisions": total_collisions,
                                "min_vocab_mass": min_vocab_mass,
                                "max_vocab_mass": max_vocab_mass,
                            }
                        ),
                        file=sys.stderr,
                        flush=True,
                    )
        return None, {
            "converted": n,
            "out": str(out_path),
            "total_collisions": total_collisions,
            "min_vocab_mass": min_vocab_mass,
            "max_vocab_mass": max_vocab_mass,
        }
    head, logits = read_mbufo_rows(a.bin)
    row = load_corpus(a.corpus)[a.index] if a.index is not None else None
    key = (
        (row["w"], row["p"], row["off"])
        if row
        else tuple(int(x) for x in a.key.split(","))
    )
    if row is not None and a.check and head["rows"] != 1:
        sys.exit(f"{a.bin}: {head} (expected rows=1)")
    r = a.row if a.row >= 0 else head["rows"] + a.row
    if not 0 <= r < head["rows"]:
        sys.exit(f"{a.bin}: row {a.row} of {head['rows']}")
    rec, info = row_to_record(
        log_softmax_f64(logits[r]), key, a.name, a.shape, tok, a.topk, tokenizer_vocab
    )
    if a.check:
        _assert_checked_record(rec, info, f"{a.bin}[{r}]", tol=a.tol)
    if row is not None:
        first = actual_first(tok, row)
        if first is not None:
            rec["actual_first"] = first
    with open(a.out, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
    info.update(
        {
            "key": list(key),
            "bin": str(a.bin),
            "header": head,
            "row": r,
            "k": len(rec["dist"]),
        }
    )
    print(json.dumps(info), file=sys.stderr)
    return rec, info


def cmd_kld(a):
    tok = load_tokenizer(a.tokenizer)
    tokenizer_vocab = tok.get_vocab_size()
    meta, logits = read_kld_row(a.kld, chunk=a.chunk, row=a.row)
    row = load_corpus(a.corpus)[a.index] if a.index is not None else None
    key = (
        (row["w"], row["p"], row["off"])
        if row
        else tuple(int(x) for x in a.key.split(","))
    )
    rec, info = row_to_record(
        log_softmax_f64(logits), key, a.name, a.shape, tok, a.topk, tokenizer_vocab
    )
    if a.check:
        _assert_checked_record(
            rec,
            info,
            f"{a.kld}[chunk={meta['chunk']},row={meta['row_in_chunk']}]",
            tol=a.tol,
        )
    if row is not None:
        first = actual_first(tok, row)
        if first is not None:
            rec["actual_first"] = first
    with open(a.out, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
    info.update(
        {"key": list(key), "kld": str(a.kld), "meta": meta, "k": len(rec["dist"])}
    )
    print(json.dumps(info), file=sys.stderr)
    return rec, info


def cmd_check(paths, tol=MASS_TOL_DEFAULT):
    all_ok = True
    results = []
    for path in paths:
        res = check_jsonl(path, tol=tol)
        results.append(res)
        print(json.dumps(res))
        if not res["ok"]:
            all_ok = False
    if not all_ok:
        sys.exit(1)
    return results


def _add_common_convert_args(p, default_shape):
    p.add_argument(
        "--corpus", default=str(CORPUS), help="corpus JSONL path (default: %(default)s)"
    )
    p.add_argument(
        "--index",
        type=int,
        default=None,
        help="corpus row index (file order) for (w, p, off) key",
    )
    p.add_argument("--key", default=None, help='"w,p,off" when --index is not given')
    p.add_argument(
        "--name", required=True, help="student name written into JSONL records"
    )
    p.add_argument(
        "--shape", default=default_shape, help="source shape tag (default: %(default)s)"
    )
    p.add_argument("--out", required=True, help="output JSONL path")
    p.add_argument(
        "--topk",
        type=int,
        default=200,
        help="top-K token ids to extract before string dedup (default: 200)",
    )
    p.add_argument(
        "--tokenizer", default=str(TOKENIZER), help="Qwen4 tokenizer.json path"
    )
    p.add_argument(
        "--check",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="assert shape invariants and |sum(exp(dist)) + tail_mass - 1| <= --tol (default: on)",
    )
    p.add_argument(
        "--tol",
        type=float,
        default=MASS_TOL_DEFAULT,
        help="tolerance for --check mass assertion (default: %(default)s)",
    )


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "--check",
        dest="check_files",
        nargs="+",
        metavar="JSONL",
        help="validate existing JSONL file(s): assert |sum(exp(dist)) + tail_mass - 1| <= --tol on every row",
    )
    ap.add_argument(
        "--tol",
        type=float,
        default=MASS_TOL_DEFAULT,
        help="tolerance for top-level --check (default: %(default)s)",
    )
    sub = ap.add_subparsers(dest="cmd", required=False)

    o = sub.add_parser(
        "osmosref",
        help="libosmos osmosref (whole-vocab F32 log-probs) -> top-K + tail JSONL record",
        description="Convert one scored row from a libosmos REF_OUT= osmosref file (values are F32 log-probs; "
        "not re-softmaxed). Colliding decoded strings keep the highest logprob in dist, and tail_mass "
        "is derived from the deduplicated dist.",
    )
    _add_common_convert_args(o, "q4x_kld")
    o.add_argument("--ref", required=True, help="osmosref file (REF_OUT=)")
    o.add_argument(
        "--row",
        type=int,
        default=-1,
        help="scored row of the file to convert (default: -1, last)",
    )
    o.set_defaults(fn=cmd_osmosref)

    h = sub.add_parser(
        "halogen-rows",
        help="halogen-tools ppl --rows-out (whole-vocab F32 logits, no header) -> top-K + tail JSONL record",
        description="Convert one row from a headerless halogen-tools ppl --rows-out ROWS.bin file (F32 logits, "
        "log-softmaxed in float64). Colliding decoded strings keep the highest logprob in dist, and "
        "tail_mass is derived from the deduplicated dist.",
    )
    _add_common_convert_args(h, "ppl")
    h.add_argument("--rows", required=True, help="ROWS.bin file (--rows-out)")
    h.add_argument(
        "--row",
        type=int,
        default=-1,
        help="logits row of the file to convert (default: -1, last)",
    )
    h.add_argument(
        "--vocab",
        type=int,
        default=HALOGEN_VOCAB,
        help="logits width (default: %(default)s = lm_head rows)",
    )
    h.set_defaults(fn=cmd_halogen_rows)

    m = sub.add_parser(
        "mbufo-rows",
        help="mbufo bench --dump-logits (mbuflgt1: 32-byte header + F32 logits) -> top-K + tail JSONL record(s)",
        description="Convert single (--bin) or directory (--dir) mbuflgt1 F32 logit dumps (log-softmaxed in float64). "
        "Colliding decoded strings keep the highest logprob in dist, and tail_mass is derived from the "
        "deduplicated dist.",
    )
    _add_common_convert_args(m, "bench-dump-logits")
    m.add_argument("--bin", default=None, help="single mbuflgt1 .bin file to convert")
    m.add_argument(
        "--dir",
        default=None,
        help="directory of <index>.bin files to convert in corpus order",
    )
    m.add_argument(
        "--limit",
        type=int,
        default=None,
        help="with --dir, convert only the first N corpus rows",
    )
    m.add_argument(
        "--overwrite",
        action="store_true",
        help="with --dir, overwrite --out instead of appending",
    )
    m.add_argument(
        "--row",
        type=int,
        default=-1,
        help="logits row of each file to convert (default: -1, last)",
    )
    m.set_defaults(fn=cmd_mbufo_rows)

    k = sub.add_parser(
        "kld",
        help="llama.cpp --kl-divergence-base .kld file (chunks of int32 n_vocab, int32 n_tokens, f32 logits) "
        "[untested against a real .kld file]",
        description="Convert one logits row from a llama.cpp `--kl-divergence-base` `.kld` file (repeated chunks "
        "of int32 n_vocab, int32 n_tokens, then n_vocab*n_tokens little-endian F32 logits; log-softmaxed "
        "in float64). UNTESTED against a real llama.cpp .kld file (verified with synthetic fixtures only). "
        "Colliding decoded strings keep the highest logprob in dist, and tail_mass is derived from the "
        "deduplicated dist.",
    )
    _add_common_convert_args(k, "llama-kld")
    k.add_argument(
        "--kld", required=True, help="llama.cpp .kld file (--kl-divergence-base)"
    )
    k.add_argument(
        "--chunk",
        type=int,
        default=None,
        help="chunk index (0-based or negative); when omitted, --row indexes globally across all chunks",
    )
    k.add_argument(
        "--row",
        type=int,
        default=-1,
        help="row index within --chunk, or global row across all chunks if --chunk is omitted (default: -1)",
    )
    k.set_defaults(fn=cmd_kld)

    c = sub.add_parser(
        "check",
        help="validate top-K + tail JSONL file(s): assert |sum(exp(dist)) + tail_mass - 1| <= 1e-3",
        description="Check every record in one or more JSONL files for finite logprobs and "
        "|sum(exp(dist)) + tail_mass - 1| <= --tol (default 1e-3).",
    )
    c.add_argument(
        "files", nargs="+", metavar="JSONL", help="JSONL file(s) to validate"
    )
    c.add_argument(
        "--tol",
        type=float,
        default=MASS_TOL_DEFAULT,
        help="mass tolerance (default: %(default)s)",
    )

    a = ap.parse_args()
    if a.check_files:
        if a.cmd is not None:
            ap.error("cannot combine top-level --check with a subcommand")
        cmd_check(a.check_files, tol=a.tol)
        return
    if a.cmd is None:
        ap.error(
            "a subcommand (osmosref, halogen-rows, mbufo-rows, kld, check) or --check JSONL... is required"
        )
    if a.cmd == "check":
        cmd_check(a.files, tol=a.tol)
        return
    if a.cmd in ("osmosref", "halogen-rows", "kld") and a.index is None and not a.key:
        ap.error(f"{a.cmd}: --index or --key")
    if a.cmd == "mbufo-rows":
        if bool(a.bin) == bool(a.dir):
            ap.error("mbufo-rows: pass exactly one of --bin or --dir")
        if a.bin and a.index is None and not a.key:
            ap.error("mbufo-rows --bin: --index or --key")
    a.fn(a)


if __name__ == "__main__":
    main()
