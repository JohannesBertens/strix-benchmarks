#!/usr/bin/env python3
"""Step 3 (kld-every-engine): Halogen 0.23.11's `halogen-tools-qwen4a3 ppl`, once a corpus row and twice (chunk 8, then
chunk 1024) -> the whole-vocabulary fp32 logits of the position after ALL of the row's ids -> top-200 + tail JSONL.

Run by run-halogen-ppl.sh, which owns the pre-flight (production stopped) and the post-flight (a trap). A ppl run
scores ONE consecutive sequence, so there is one container a run and one run a (row, chunk): the saved ids as a raw
little-endian int32 buffer (IDS.bin: halogen_tools.py's write_ids packs "<%di", no header), --rows-out with
--rows (n - 1)-n: ppl keeps only the scored positions of a run (n ids: rows 0..n - 2, each predicting the token after
it), so the file is the row's ids + [one extra token] and the row is the last one, n - 1, the one that has consumed all
n of the row's ids (learn() shows that no row reads the extra token):

    podman run --rm --name hal-kld-ppl <the script's flags, mounts and env; no port> --entrypoint halogen-tools-qwen4a3
        ghcr.io/peonist-ai/halogen-flash-server:0.23.11 ppl /models/qwen4-35b-a3b-ht4.hgn --ids IDS.bin --chunk 8|1024
        --rows-out ROWS.bin --rows (n - 1)-n [--seq n + 1] --json

The row is log-softmaxed in float64 (scripts/common/kld_ref.py) and appended. learn() runs first: a 64-token file, row 0's
whole dump against ppl's own --out NLL.bin (which position predicts which token), the last row against the Dec 9 HTTP
log of the same row, and the cost of a run cold and warm. rows() then goes through the corpus in file order while the
rows fit in --budget-seconds (N is what completed; all 1,180 when they fit).

--stand-in is a dry run's (a script that answers like the tool: no GPU, no container).
"""

import argparse
import hashlib
import json
import os
import shutil
import signal
import statistics
import struct
import subprocess
import sys
import time
from array import array
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts/common"))
import kld_ref  # noqa: E402

IMAGE = os.environ.get(
    "HALOGEN_IMAGE", "ghcr.io/peonist-ai/halogen-flash-server:0.23.11"
)
TOOLS = "halogen-tools-qwen4a3"
CONTAINER = f"strix-hal-ppl-{os.getpid()}"
MODELS = Path(os.environ.get("HALOGEN_MODELS", Path.home() / "halogen-models-qwen4"))
CKPT = (
    "/models/qwen4-35b-a3b-ht5.hgn"
    if os.getenv("HALOGEN_BENCH_PACK") == "ht5"
    else "/models/qwen4-35b-a3b-ht4.hgn"
)
NGRAM = "/models/qwen4-35b-a3b-ht4-ngram.hgn"  # entrypoint.sh check_ngram_table, for a ppl run
TUNE_PLAN = "/opt/halogen/qwen4a3-tune.plan"  # entrypoint.sh tuning_plan_copy copies it to /tmp/halogen-tune.plan
HTTP_LOG = REPO / "data/halogen-http.jsonl"
TEACHER_LOG = REPO / "data/bf16/kld-bf16-raw.jsonl"
CONFIGS = (
    (8, "halogen-ht4-chunk8", "kld-halogen-chunk8-raw.jsonl"),
    (1024, "halogen-ht4-chunk1024", "kld-halogen-chunk1024-raw.jsonl"),
)
VOCAB = kld_ref.HALOGEN_VOCAB
DUMMY = 220  # " ": the extra token where a row has no continuation, and the padding of a --seq batch
OTHER = 279  # " the": the learn phase's other extra token (should the real next one be DUMMY)

CURRENT = None  # the `podman run` a signal is to reach: this driver's own child, by the pid Popen holds
STOP = False
STAND_IN = False  # a dry run's --stand-in: no container to stop


def on_signal(signum, _frame):
    global STOP
    STOP = True
    abort_current()


def abort_current():
    c = CURRENT
    if c is None or c.poll() is not None:
        return
    if not STAND_IN:  # the container by name (a stand-in is no container); then the client, by the pid Popen holds
        subprocess.run(
            ["podman", "stop", "-t", "10", CONTAINER],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=120,
        )
    c.kill()
    try:
        c.wait(timeout=30)
    except subprocess.TimeoutExpired:
        pass


def cell(v):  # a manifest cell: a JSON null as nothing
    return "" if v is None else v


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def write_ids(path, ids):
    Path(path).write_bytes(struct.pack("<%di" % len(ids), *ids))


def read_f32(path):
    a = array("f")
    with open(path, "rb") as f:
        a.fromfile(f, os.path.getsize(path) // 4)
    if sys.byteorder != "little":
        a.byteswap()
    return a


def compare(x, y):
    d = [abs(u - v) for u, v in zip(x, y) if u != v]
    return {
        "floats_compared": min(len(x), len(y)),
        "floats_differing": len(d),
        "max_abs_diff": max(d) if d else 0.0,
    }


def fit(points):
    """(load seconds, seconds a token) of [(n tokens, seconds a run)] by least squares, each held at >= 0"""
    if (
        len({n for n, _ in points}) < 2
    ):  # too few to fit: what there is over a 70 tokens a second decode
        n, s = points[0] if points else (0, 0.5)
        return max(0.5, s - n / 70.0), 1.0 / 70.0
    x = [p[0] for p in points]
    y = [p[1] for p in points]
    mx, my = statistics.fmean(x), statistics.fmean(y)
    v = sum((a - mx) ** 2 for a in x)
    rate = max(0.0, sum((a - mx) * (b - my) for a, b in zip(x, y)) / v)
    return max(0.5, my - rate * mx), rate


MANIFEST_HEAD = (
    "tag\tindex\tw\tp\toff\tn_ids\tchunk\trows\tseq\tattempts\twall_seconds\ttool_seconds\trows_file\t"
    "sha256\tlogits_rows\targmax_id\tgen\thttp_gen\thttp_gen_same\tvocab_mass\ttop_mass\ttail_mass\t"
    "collisions\tk\tppl\tnll\tactual_first"
)


class Driver:
    def __init__(self, a):
        self.a = a
        self.out_dir, self.work = Path(a.out_dir), Path(a.work)
        self.run_json, self.manifest = Path(a.run_json), Path(a.manifest)
        self.log_path = Path(
            a.tool_log
        )  # every run's command line, stderr and stdout, in full
        for p in (
            self.out_dir,
            self.work / "in",
            self.work / "runs",
            self.run_json.parent,
            self.manifest.parent,
            self.log_path.parent,
        ):
            p.mkdir(parents=True, exist_ok=True)
        self.outs = {c: self.out_dir / f for c, _, f in CONFIGS}
        self.names = {c: nme for c, nme, _ in CONFIGS}
        self.tok = kld_ref.load_tokenizer(a.tokenizer)
        self.tok_vocab = self.tok.get_vocab_size()
        self.corpus = kld_ref.load_corpus(a.corpus)
        self.http = {
            (r["w"], r["p"], r["off"]): r for r in self._jsonl(HTTP_LOG) if "dist" in r
        }
        self.teacher = {
            (r["w"], r["p"], r["off"]): r
            for r in self._jsonl(TEACHER_LOG)
            if "dist" in r
        }
        self.keys = {
            c: [(r["w"], r["p"], r["off"]) for r in self._jsonl(p)]
            for c, p in self.outs.items()
        }
        self.done = set(self.keys[8]) & set(
            self.keys[1024]
        )  # a resumed run: the rows both files hold stand
        self.state = (
            json.loads(self.run_json.read_text()) if self.run_json.exists() else {}
        )
        self.seconds, self.failures, self.timing, self.scored = (
            [],
            [],
            {8: [], 1024: []},
            [],
        )
        for c in (8, 1024):  # a resumed run: the runs measured before it
            if not self.timing[c]:
                self.timing[c] = [
                    tuple(p)
                    for p in self.state.get("timing_points", {}).get(str(c), [])
                ]
        if (
            "scored_rows" in self.state
        ):  # a resumed run: an earlier process's rows stay on record apart from this one's
            self.state.setdefault("earlier_runs_scored_rows", []).extend(
                self.state.pop("scored_rows")
            )
        self.runs = 0
        self.t_start = time.monotonic()
        self.log = self.log_path.open("a", encoding="utf-8")
        self.man = self.manifest.open("a", encoding="utf-8")
        if self.man.tell() == 0:
            self.man.write(MANIFEST_HEAD + "\n")
        self.files = {
            c: p.open("a", encoding="utf-8", buffering=1) for c, p in self.outs.items()
        }  # a line a write
        self.jsonl = (self.out_dir / "halogen-ppl-json.jsonl").open(
            "a", encoding="utf-8"
        )  # what --json printed, a run a line
        self.pristine = self.work / "qwen4a3-tune.plan"

    def close(self):
        for f in (self.log, self.man, self.jsonl, *self.files.values()):
            f.close()

    def refresh_keys(self):
        self.keys = {
            c: [(r["w"], r["p"], r["off"]) for r in self._jsonl(p)]
            for c, p in self.outs.items()
        }

    @staticmethod
    def _jsonl(path):
        if not Path(path).exists():
            return []
        lines = [
            l for l in Path(path).read_text(encoding="utf-8").split("\n") if l.strip()
        ]
        if (
            not Path(path).read_bytes().endswith(b"\n")
        ):  # a partial last line (a writer still appending)
            lines = lines[:-1]
        return [json.loads(l) for l in lines]

    def prepare(self):
        """the image's tuning plan for this geometry, as entrypoint.sh's tuning_plan_copy serves it; the image's digest"""
        if self.a.stand_in:
            self.state["image"] = "dry run (a stand-in)"
            return
        exists = (
            subprocess.run(
                ["podman", "container", "exists", CONTAINER], capture_output=True
            ).returncode
            == 0
        )
        if exists:  # an earlier run's, never another step's: this name is this step's
            st = subprocess.run(
                ["podman", "inspect", CONTAINER, "--format", "{{.State.Status}}"],
                capture_output=True,
                text=True,
            ).stdout.strip()
            print(
                f"[driver] {CONTAINER} is there from an earlier run ({st}): stopping and removing it",
                flush=True,
            )
            subprocess.run(
                ["podman", "stop", "-t", "10", CONTAINER], capture_output=True
            )
            subprocess.run(["podman", "rm", CONTAINER], capture_output=True)
        want = subprocess.run(
            [
                "podman",
                "run",
                "--rm",
                "--name",
                CONTAINER,
                "--pull=never",
                "--entrypoint",
                "sha256sum",
                IMAGE,
                TUNE_PLAN,
            ],
            capture_output=True,
            text=True,
        ).stdout.split()[0]
        if not (self.pristine.exists() and sha256(self.pristine) == want):
            data = subprocess.run(
                [
                    "podman",
                    "run",
                    "--rm",
                    "--name",
                    CONTAINER,
                    "--pull=never",
                    "--entrypoint",
                    "cat",
                    IMAGE,
                    TUNE_PLAN,
                ],
                capture_output=True,
            ).stdout
            self.pristine.write_bytes(data)
        digest = subprocess.run(
            ["podman", "image", "inspect", IMAGE, "--format", "{{.Digest}}"],
            capture_output=True,
            text=True,
        ).stdout.strip()
        self.state["image"] = {
            "image": IMAGE,
            "digest": digest,
            "tools": TOOLS,
            "tune_plan": {
                "in_the_image": TUNE_PLAN,
                "sha256": want,
                "bytes": self.pristine.stat().st_size,
                "pristine_copy": str(self.pristine),
            },
        }
        print(
            f"[driver] image {digest}; tuning plan {TUNE_PLAN} sha256 {want}",
            flush=True,
        )

    def ppl(self, tag, ids, chunk, lo, hi, seq=None, nll=False):
        """one ppl run on `ids` (positions [lo, hi) dumped): (rc, wall seconds, stdout, stderr, the tool's JSON or None).
        Every run's files are under work/runs/<tag>; the command line, stderr and stdout go to the tool log."""
        global CURRENT
        run_dir = self.work / "runs" / tag
        run_dir.mkdir(parents=True, exist_ok=True)
        ids_path = self.work / "in" / f"{tag}.ids.bin"
        write_ids(ids_path, ids)
        for p in ("ROWS.bin", "NLL.bin"):
            if (run_dir / p).exists():
                (run_dir / p).unlink()
        w = "/work/"  # the work directory, mounted there (a stand-in maps it back with KLD_STANDIN_WORK)
        if self.a.stand_in:
            front = [sys.executable, self.a.stand_in]
        else:
            plan = run_dir / "halogen-tune.plan"
            shutil.copyfile(
                self.pristine, plan
            )  # a fresh copy a run: the engine may rewrite the file at exit
            front = [
                "podman",
                "run",
                "--rm",
                "--name",
                CONTAINER,
                "--cgroups=disabled",
                "--security-opt",
                "label=disable",
                "--pull=never",
                "--group-add",
                "keep-groups",
                "--ulimit",
                "memlock=-1",
                "--device",
                "/dev/kfd",
                "--device",
                "/dev/dri",
                "-v",
                f"{MODELS}:/models:ro",
                "-v",
                f"{MODELS}/tokenizer:/tokenizer:ro",
                "-v",
                f"{self.work}:/work",
                "-v",
                f"{plan}:/tmp/halogen-tune.plan",
                "-e",
                "HALOGEN_ARCH=gfx1151",
                "-e",
                f"HALOGEN_CHECKPOINT={CKPT}",
                "-e",
                "HALOGEN_TOKENIZER=/tokenizer",
                "-e",
                "HALOGEN_MODEL_ID=bench",
                "-e",
                "HALOGEN_API_PORT=8731",
                "-e",
                "HALOGEN_BIND=0.0.0.0",
                "-e",
                "HALOGEN_PROMPT_CACHE=0",
                "-e",
                "HALOGEN_PLD=0",
                "-e",
                "HALOGEN_TEMPERATURE=0",
                "-e",
                "HF_HUB_OFFLINE=1",
                "-e",
                "TRANSFORMERS_VERBOSITY=error",
                "-e",
                f"HALOGEN_NGRAM_TABLE={NGRAM}",
                "-e",
                "HALOGEN_MATMUL_TUNING_FILE=/tmp/halogen-tune.plan",
                "--entrypoint",
                TOOLS,
                IMAGE,
            ]
        cmd = front + [
            "ppl",
            CKPT,
            "--ids",
            f"{w}in/{tag}.ids.bin",
            "--chunk",
            str(chunk),
            "--rows-out",
            f"{w}runs/{tag}/ROWS.bin",
            "--rows",
            f"{lo}-{hi}",
        ]
        if seq is not None:
            cmd += ["--seq", str(seq)]
        if nll:
            cmd += ["--out", f"{w}runs/{tag}/NLL.bin"]
        cmd += ["--json"]
        env = dict(os.environ, KLD_STANDIN_WORK=str(self.work))
        t0 = time.monotonic()
        CURRENT = subprocess.Popen(
            cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        try:
            out, err = CURRENT.communicate(timeout=self.a.timeout)
        except subprocess.TimeoutExpired:
            abort_current()
            out, err = CURRENT.communicate()
            err += f"\n[driver] stopped after {self.a.timeout} s\n"
        rc, CURRENT = CURRENT.returncode, None
        secs = time.monotonic() - t0
        self.runs += 1
        (run_dir / "stdout").write_text(out, encoding="utf-8")
        (run_dir / "stderr").write_text(err, encoding="utf-8")
        self.log.write(
            f"\n===== run {self.runs} [{tag}] chunk {chunk} rows {lo}-{hi} seq {seq} rc {rc} {secs:.2f}s\n"
            f"$ {' '.join(cmd)}\n--- stderr\n{err}--- stdout\n{out}"
        )
        self.log.flush()
        try:
            obj = json.loads(out)
        except ValueError:
            obj = None
        if obj is not None:
            self.jsonl.write(out.strip() + "\n")
            self.jsonl.flush()
        return rc, secs, out, err, obj

    def convert(self, row, chunk, logits_row):
        """one whole-vocabulary fp32 logits row -> (the JSONL record, diagnostics) for the corpus row's position"""
        rec, info = kld_ref.row_to_record(
            kld_ref.log_softmax_f64(logits_row),
            (row["w"], row["p"], row["off"]),
            self.names[chunk],
            "ppl",
            self.tok,
            self.a.topk,
            self.tok_vocab,
        )
        first = kld_ref.actual_first(self.tok, row)
        if first is not None:
            rec["actual_first"] = first
        return rec, info

    def vs_http(self, rec):
        """a converted row against the Dec 9 HTTP log's row of the same position (halogen-ht4, 1 token over HTTP)"""
        h = self.http.get((rec["w"], rec["p"], rec["off"]))
        if h is None:
            return None
        next(iter(h["dist"]))  # the server's order: the most probable first
        d = [
            abs(rec["dist"][t] - lp) for t, lp in h["dist"].items() if t in rec["dist"]
        ]
        return {
            "http_gen": h["gen"],
            "gen_same": rec["gen"] == h["gen"],
            "max_abs_logprob_diff_over_http_top": max(d) if d else None,
            "http_tokens": len(h["dist"]),
            "http_tokens_in_student_top": len(d),
        }

    def extra(self, row):
        """the one token after a row's ids, which makes the position after ALL of them a scored one: the corpus
        continuation's first (bench_kld.py's actual_first), else 220 (" ")"""
        ids = (
            self.tok.encode(row["actual"], add_special_tokens=False).ids[:1]
            if row.get("actual")
            else []
        )
        return ids[0] if ids else DUMMY

    def learn(self):
        """the tool on a 64-token file and on rows 0 and 1. ppl keeps the n - 1 SCORED positions of n ids (the third
        start of this step: --rows 63-64 of 64 ids wrote 0 bytes), row i predicting token i + 1 - so the position
        after ALL of a row's n ids is row n - 1, the last, of a run on ids + [one more token]: --rows (n - 1)-n. Checked
        here: the ROWS.bin format; NLL.bin against the rows at every position; that no row reads the extra token
        (another one gives the same rows); the last row against the Dec 9 HTTP log of the same position; a --seq batch
        of two rows against single rows; and what a run costs, cold and warm"""
        row, row1 = self.corpus[0], self.corpus[1]
        ids = [int(v) for v in row["ids"]]
        n = len(ids)
        key = (row["w"], row["p"], row["off"])
        ext, other = self.extra(row), OTHER
        L = self.state["learn"] = {
            "row": 0,
            "n_ids": n,
            "key": list(key),
            "extra_token": ext,
            "other_extra_token": other,
            "prior_start": "the third start of this step: 64 ids, --rows 63-64 -> ROWS.bin of 0 "
            "bytes, NLL.bin of 63 F32 (--rows indexes the n - 1 scored positions)",
        }
        runs = L["runs"] = {}

        def go(name, ids_, chunk, lo, hi, seq=None, nll=False):
            rc, secs, out, err, obj = self.ppl(
                f"learn-{name}", ids_, chunk, lo, hi, seq=seq, nll=nll
            )
            runs[name] = {
                "chunk": chunk,
                "rows": [lo, hi],
                "seq": seq,
                "rc": rc,
                "seconds": secs,
                "json": obj,
                "last_stderr_line": (err.strip().splitlines() or [""])[-1],
                "files": str(self.work / "runs" / f"learn-{name}"),
            }
            print(
                f"[driver] learn {name}: chunk {chunk} rows {lo}-{hi} seq {seq} rc {rc} {secs:.2f}s",
                flush=True,
            )
            return rc

        def path(name, f="ROWS.bin"):
            return self.work / "runs" / f"learn-{name}" / f

        def size(name, f="ROWS.bin"):
            p = path(name, f)
            return p.stat().st_size if p.exists() else None

        def fail(name):
            return RuntimeError(
                f"ppl run {name} failed: {runs[name]['last_stderr_line']}"
            )

        def rows_of(name):
            return kld_ref.read_halogen_rows(path(name), VOCAB)

        def check_nll(
            name, ids_
        ):  # NLL[i] = -log p(row i)[token i + 1] at every position, against the other reading
            dumped, nll, lp = (
                rows_of(name),
                [float(v) for v in read_f32(path(name, "NLL.bin"))],
                {},
            )

            def f(i):
                if i not in lp:
                    lp[i] = kld_ref.log_softmax_f64(dumped[i])
                return lp[i]

            d = [
                abs(-f(i)[ids_[i + 1]] - v)
                for i, v in enumerate(nll)
                if i + 1 < len(ids_)
            ]
            alt = [
                abs(-f(i + 1)[ids_[i + 1]] - v)
                for i, v in enumerate(nll)
                if i + 1 < len(dumped)
            ]
            return {
                "ids": len(ids_),
                "logits_rows": len(dumped),
                "rows_bytes": size(name),
                "nll_entries": len(nll),
                "expected_nll": len(ids_) - 1,
                "positions": len(d),
                "max_abs_diff_nll_i_is_minus_logp_of_row_i_for_token_i+1": max(d)
                if d
                else None,
                "max_abs_diff_the_other_reading_row_i+1": max(alt) if alt else None,
            }, dumped

        def many(
            xs, ys
        ):  # row by row: the floats differing over all rows, and the largest difference
            r = [compare(x, y) for x, y in zip(xs, ys)]
            return {
                "rows_compared": len(r),
                "rows_identical": sum(1 for v in r if not v["floats_differing"]),
                "floats_differing": sum(v["floats_differing"] for v in r),
                "max_abs_diff": max((v["max_abs_diff"] for v in r), default=0.0),
            }

        # 1: 64 ids, every row there is (the cold run). 2: the same and one more token, every row.
        tiny = ids[:64]
        if go("tiny64-c8-all", tiny, 8, 0, 63, seq=64, nll=True):
            raise fail("tiny64-c8-all")
        if go("tiny64e-c8-all", tiny + [ext], 8, 0, 64, seq=65, nll=True):
            raise fail("tiny64e-c8-all")
        # the ROWS.bin format, from two whole dumps (try 1: no header and 248,320 F32 a row; 2: the tokenizer's 248,077)
        fmt = {"tries": []}
        for vocab in (VOCAB, self.tok_vocab):
            per = vocab * 4
            got = {k: size(k) / per for k in ("tiny64-c8-all", "tiny64e-c8-all")}
            fmt["tries"].append(
                {
                    "hypothesis": f"no header, a row {vocab} F32 = {per} bytes",
                    "rows_by_file": got,
                }
            )
            if all(v == int(v) for v in got.values()) and got["tiny64-c8-all"] == 63.0:
                fmt.update(header_bytes=0, vocab=vocab, determined=True)
                break
        L["rows_bin_format"] = fmt
        if not fmt.get("determined"):
            raise RuntimeError(
                f"ROWS.bin: not whole rows without a header: {json.dumps(fmt)}"
            )
        c1, r1 = check_nll("tiny64-c8-all", tiny)
        c2, r2 = check_nll("tiny64e-c8-all", tiny + [ext])
        for c in (c1, c2):
            ok, alt = (
                c["max_abs_diff_nll_i_is_minus_logp_of_row_i_for_token_i+1"],
                c["max_abs_diff_the_other_reading_row_i+1"],
            )
            if (
                ok is None
                or ok > 5e-3
                or (alt is not None and alt <= max(10 * ok, 0.01))
            ):
                raise RuntimeError(
                    f"ppl: NLL.bin is not -log p(row i)[token i + 1]: {json.dumps(c)}"
                )
        L["tiny64"] = {
            "64_ids_every_row": c1,
            "64_ids_and_one_more_every_row": c2,
            "the_64_rows_of_the_second_run_against_the_63_of_the_first": many(
                r2[:63], r1
            ),
        }
        L["off_by_one"] = {
            "conclusion": "for n ids ppl keeps the n - 1 scored positions: logits row i is the distribution after "
            "consuming ids[0..i] and predicts token i + 1 (NLL.bin[i] is its NLL of that token). The "
            "position after ALL of a row's n ids is row n - 1 of a run on ids + [one more token] (n + 1 tokens, "
            "rows 0..n - 1): --rows (n - 1)-n.",
            "confirmed": True,
        }

        # 3-5: row 0 and its extra token: every row (chunk 8), its last row alone, and with another extra token
        ids_e = ids + [ext]
        if go("row0-c8-all", ids_e, 8, 0, n, seq=n + 1, nll=True):
            raise fail("row0-c8-all")
        if go("row0-c8-last", ids_e, 8, n - 1, n, seq=n + 1):
            raise fail("row0-c8-last")
        if go("row0-c8-other", ids + [other], 8, n - 1, n, seq=n + 1):
            raise fail("row0-c8-other")
        c3, r3 = check_nll("row0-c8-all", ids_e)
        ok, alt = (
            c3["max_abs_diff_nll_i_is_minus_logp_of_row_i_for_token_i+1"],
            c3["max_abs_diff_the_other_reading_row_i+1"],
        )
        if ok is None or ok > 5e-3 or (alt is not None and alt <= max(10 * ok, 0.01)):
            raise RuntimeError(
                f"ppl on row 0: NLL.bin is not -log p(row i)[token i + 1]: {json.dumps(c3)}"
            )
        last8 = rows_of("row0-c8-last")[0]
        L["row0"] = {
            "every_row": c3,
            "last_row_alone_against_the_whole_dump": compare(last8, r3[-1]),
            "another_extra_token_gives_the_same_row": compare(
                last8, rows_of("row0-c8-other")[0]
            ),
            "its_first_63_rows_against_the_64_token_file": many(r3[:63], r1),
        }
        L["extra_token_never_read"] = {
            "another_extra_token": compare(last8, rows_of("row0-c8-other")[0]),
            "the_rows_before_it": L["tiny64"][
                "the_64_rows_of_the_second_run_against_the_63_of_the_first"
            ],
        }

        # 6-8: chunk 1024, the prefill kernels: --seq must be at least the chunk (refused at n + 1 < 1024)
        go("row0-c1024-seq", ids_e, 1024, n - 1, n, seq=n + 1)
        go("tiny64e-c1024", tiny + [ext], 1024, 63, 64, seq=None)
        r1024 = "row0-c1024-seq" if runs["row0-c1024-seq"]["rc"] == 0 else None
        if not r1024:
            if go("row0-c1024", ids_e, 1024, n - 1, n, seq=None):
                raise fail("row0-c1024")
            r1024 = "row0-c1024"
        last1024 = rows_of(r1024)[0]
        L["chunk1024_seq"] = {
            "accepted_equal_to_the_run": runs["row0-c1024-seq"]["rc"] == 0,
            "message_when_refused": None
            if runs["row0-c1024-seq"]["rc"] == 0
            else runs["row0-c1024-seq"]["last_stderr_line"],
        }
        L["chunk8_against_chunk1024_row0"] = compare(last8, last1024)
        L["last_row"] = {}
        for c, lg in ((8, last8), (1024, last1024)):
            rec, info = self.convert(row, c, lg)
            t = self.teacher.get(key)
            L["last_row"][f"chunk{c}"] = {
                "gen": rec["gen"],
                "argmax_id": info["argmax_id"],
                "top_logprob": info["max_logprob"],
                "kth_logprob": info["kth_logprob"],
                "vocab_mass": info["vocab_mass"],
                "tail_mass": rec["tail_mass"],
                "collisions": info["collisions"],
                "k": len(rec["dist"]),
                "teacher_gen": t["gen"] if t else None,
                "gen_same_as_teacher": rec["gen"] == t["gen"] if t else None,
                "vs_http": self.vs_http(rec),
            }
        self.save()
        print(
            f"[driver] learn: ROWS.bin {json.dumps(fmt)}; off-by-one {json.dumps(L['off_by_one']['conclusion'])}",
            flush=True,
        )
        print(f"[driver] learn: last row {json.dumps(L['last_row'])}", flush=True)

        # 9-10: two rows in one file as two --seq sequences  (row 0's target is the dump's first row, row 1's the last)
        # (ppl: "the state resets at each"), against row 1 alone
        ids1 = [int(v) for v in row1["ids"]]
        ids1_e = ids1 + [self.extra(row1)]
        lb = max(len(ids_e), len(ids1_e))
        if go(
            "batch2-c8",
            ids_e + [DUMMY] * (lb - len(ids_e)) + ids1_e,
            8,
            n - 1,
            lb + len(ids1),
            seq=lb,
        ):
            raise fail("batch2-c8")
        if go("row1-c8-last", ids1_e, 8, len(ids1) - 1, len(ids1), seq=len(ids1) + 1):
            raise fail("row1-c8-last")
        rb = rows_of("batch2-c8")
        L["seq_batch_of_two"] = {
            "file": "row 0 + its extra token + padding to L, then row 1 + its extra token (L = the longer run)",
            "L": lb,
            "padding_token": DUMMY,
            "dumped_rows": [n - 1, lb + len(ids1)],
            "row0_target_in_the_batch_against_row0_alone": compare(rb[0], r3[-1]),
            "row1_target_in_the_batch_against_row1_alone": compare(
                rb[lb + len(ids1) - n], rows_of("row1-c8-last")[0]
            ),
        }
        L["cold_and_warm"] = {
            "cold_64_ids": runs["tiny64-c8-all"]["seconds"],
            "warm_65_ids": runs["tiny64e-c8-all"]["seconds"],
        }

        # what a run costs: (load seconds, seconds a token) a chunk, from a warm 65-token run and row 0's last row
        for c, t in ((8, "tiny64e-c8-all"), (1024, "tiny64e-c1024")):
            self.timing[c] = [
                (65, runs[t]["seconds"]),
                (n + 1, runs["row0-c8-last" if c == 8 else r1024]["seconds"]),
            ]
        total = sum(self.est(len(r["ids"]) + 1) for r in self.corpus)
        self.state["decision"] = {
            "budget_seconds": self.a.budget_seconds,
            "fits": {str(c): fit(self.timing[c]) for c in (8, 1024)},
            "projected_seconds_all_rows_both_chunks": total,
            "rows_in_corpus": len(self.corpus),
            "all_rows_fit": total <= self.a.budget_seconds,
            "rule": "a row is started while it and both its runs are projected to end inside the budget, counted from "
            "the driver's start (the learning runs included); N is what completed",
        }
        L["complete"] = True
        self.save()
        print(f"[driver] decision: {json.dumps(self.state['decision'])}", flush=True)

    def est(self, n):
        """both runs of a row of n ids, wall seconds, a tenth over the projection"""
        return (
            1.10
            * sum(
                fit(self.timing[c])[0] + n * fit(self.timing[c])[1] for c in (8, 1024)
            )
            + 0.5
        )

    def finish(self, i, row, res):
        """the two ROWS.bin of row i -> two records, appended; two manifest lines"""
        n, secs = len(row["ids"]), {}
        recs = {}
        for chunk in (8, 1024):
            rc, secs[chunk], obj = res[chunk][:3]
            path = self.work / "runs" / f"r{i:04d}-c{chunk}" / "ROWS.bin"
            logits = kld_ref.read_halogen_rows(path, VOCAB)
            if len(logits) != 1:
                raise RuntimeError(f"{path}: {len(logits)} logits rows, not 1")
            rec, info = self.convert(row, chunk, logits[0])
            recs[chunk] = rec
            self.files[chunk].write(json.dumps(rec, ensure_ascii=False) + "\n")
            self.files[chunk].flush()
            os.fsync(
                self.files[chunk].fileno()
            )  # on disk before the row counts as done
            vs = self.vs_http(rec) or {}
            self.man.write(
                f"r{i:04d}-c{chunk}\t{i}\t{row['w']}\t{row['p']}\t{row['off']}\t{n}\t{chunk}\t{n - 1}-{n}\t"
                f"{'' if (chunk == 1024 and not self.seq1024) else n + 1}\t{res[chunk][3]}\t{secs[chunk]:.2f}\t"
                f"{'' if not obj else cell(obj.get('seconds'))}\t{path}\t{sha256(path)}\t1\t{info['argmax_id']}\t"
                f"{json.dumps(rec['gen'], ensure_ascii=False)}\t{json.dumps(vs.get('http_gen'), ensure_ascii=False)}\t"
                f"{'' if 'gen_same' not in vs else int(vs['gen_same'])}\t{info['vocab_mass']:.12f}\t"
                f"{info['top_mass']:.9f}\t{rec['tail_mass']:.9f}\t{info['collisions']}\t{len(rec['dist'])}\t"
                f"{'' if not obj else cell(obj.get('ppl'))}\t{'' if not obj else cell(obj.get('nll'))}\t"
                f"{json.dumps(rec.get('actual_first'), ensure_ascii=False)}\n"
            )
            self.timing[chunk].append((n, secs[chunk]))
        self.man.flush()
        self.done.add((row["w"], row["p"], row["off"]))
        self.scored.append(
            {
                "index": i,
                "key": [row["w"], row["p"], row["off"]],
                "n_ids": n,
                "seconds": {str(c): secs[c] for c in (8, 1024)},
                "gen": {str(c): recs[c]["gen"] for c in (8, 1024)},
            }
        )
        vs = self.vs_http(recs[8]) or {}
        print(
            f"[driver] row {i} w={row['w']} p={row['p']} off={row['off']} n={n}: chunk8 {secs[8]:.2f}s "
            f"chunk1024 {secs[1024]:.2f}s gen {recs[8]['gen']!r}/{recs[1024]['gen']!r} http {vs.get('http_gen')!r} "
            f"[{time.monotonic() - self.t_start:.0f} s]",
            flush=True,
        )

    def rows(self):
        """the corpus in file order, while a row and its two runs are projected to end inside the budget"""
        a = self.a
        deadline = self.t_start + a.budget_seconds
        max_seconds = a.max_seconds or a.budget_seconds * 1.3 + 600
        planned = min(a.max_rows or len(self.corpus), len(self.corpus))
        self.seq1024 = self.state["learn"]["chunk1024_seq"]["accepted_equal_to_the_run"]
        stopped_at = cause = None
        self.t_rows = time.monotonic()
        for i in range(planned):
            row = self.corpus[i]
            key = (row["w"], row["p"], row["off"])
            if key in self.done:
                continue
            n = len(row["ids"])
            ids_e = [int(v) for v in row["ids"]] + [self.extra(row)]  # n + 1 tokens
            now = time.monotonic()
            if STOP:
                stopped_at, cause = i, "a signal"
            elif now - self.t_start > max_seconds:
                stopped_at, cause = i, f"the {max_seconds:.0f} s run limit"
            elif now + self.est(n + 1) > deadline:
                stopped_at, cause = (
                    i,
                    (
                        f"the {a.budget_seconds:.0f} s budget: row {i} ({n} ids) is projected at "
                        f"{self.est(n + 1):.1f} s, both runs"
                    ),
                )
            if stopped_at is not None:
                print(f"[driver] no new row from {i} on ({cause})", flush=True)
                break
            res = {}
            for chunk in (8, 1024):
                seq = n + 1 if (chunk == 8 or self.seq1024) else None
                for attempt in (1, 2):
                    if STOP:
                        break
                    rc, secs, out, err, obj = self.ppl(
                        f"r{i:04d}-c{chunk}", ids_e, chunk, n - 1, n, seq=seq
                    )
                    if rc == 0 or attempt == 2 or len(self.failures) >= 2:
                        break  # a second try a run, while fewer than three rows have failed
                    print(
                        f"[driver] row {i} chunk {chunk}: attempt 1 rc {rc}; retrying",
                        flush=True,
                    )
                res[chunk] = (
                    rc,
                    secs,
                    obj,
                    attempt,
                    (err.strip().splitlines() or [""])[-1],
                )
                if rc != 0 or STOP:
                    break
            if STOP:
                stopped_at, cause = i, "a signal"
                print(f"[driver] interrupted at row {i}", flush=True)
                break
            if any(res[c][0] != 0 for c in res):
                self.failures.append(
                    {
                        "index": i,
                        "key": list(key),
                        "n_ids": n,
                        "runs": {
                            str(c): {
                                "rc": v[0],
                                "attempts": v[3],
                                "seconds": v[1],
                                "last_line": v[4],
                            }
                            for c, v in res.items()
                        },
                    }
                )
                print(
                    f"[driver] row {i} FAILED: {json.dumps(self.failures[-1]['runs'])}",
                    flush=True,
                )
                self.save()
                if len(self.failures) >= 3:
                    stopped_at, cause = i + 1, "three rows failed"
                    print("[driver] three rows failed: stopping", flush=True)
                    break
                continue
            self.finish(i, row, res)
            self.save()
        self.refresh_keys()
        not_reached = sum(
            1
            for r in self.corpus[:planned]
            if (r["w"], r["p"], r["off"]) not in self.done
        )
        self.save(
            rows_planned=planned,
            stopped_at=stopped_at,
            stopped_because=cause,
            rows_not_reached=not_reached,
        )
        print(
            f"[driver] done: {len(set(self.keys[8]) & set(self.keys[1024]))} rows in both files; planned {planned}, "
            f"not reached {not_reached}, failures {len(self.failures)}; the same rows in both files: "
            f"{self.keys[8] == self.keys[1024]}",
            flush=True,
        )

    def save(self, **more):
        both = [r for r in self.scored if tuple(r["key"]) in self.done]
        self.state.update(
            {
                "rows_in_both_files": len(self.done),
                "rows_scored_this_run": len(both),
                "same_rows_in_both_files": self.keys[8] == self.keys[1024],
                "seconds_this_run": time.monotonic() - self.t_start,
                "failures": self.failures,
                "stopped_by_signal": STOP,
                "scored_rows": self.scored,
                "seconds_per_run_this_run": {
                    str(c): (
                        {
                            "min": min(s),
                            "median": statistics.median(s),
                            "mean": statistics.fmean(s),
                            "max": max(s),
                            "runs": len(s),
                        }
                        if (s := [p[1] for p in self.timing[c]])
                        else None
                    )
                    for c in (8, 1024)
                },
                "seconds_per_row_both_runs_this_run": (
                    {
                        "min": min(v),
                        "median": statistics.median(v),
                        "mean": statistics.fmean(v),
                        "max": max(v),
                    }
                    if (v := [sum(r["seconds"].values()) for r in both])
                    else None
                ),
                "scored_rows_seconds_this_run": time.monotonic() - self.t_rows
                if hasattr(self, "t_rows")
                else None,
                "out_dir": str(self.out_dir),
                "work": str(self.work),
                "tool_log": str(self.log_path),
                "manifest": str(self.manifest),
                "topk": self.a.topk,
                "tokenizer": str(self.a.tokenizer),
                "invocation": {
                    "image": IMAGE,
                    "entrypoint": TOOLS,
                    "container_name": CONTAINER,
                    "ports": "none (no server)",
                    "mounts": [
                        f"{MODELS}:/models:ro",
                        f"{MODELS}/tokenizer:/tokenizer:ro",
                        f"{self.work}:/work",
                        "<a fresh copy of the image's /opt/halogen/qwen4a3-tune.plan>:/tmp/halogen-tune.plan",
                    ],
                    "command": f"ppl {CKPT} --ids /work/in/<tag>.ids.bin --chunk 8|1024 --rows-out /work/runs/<tag>/ROWS.bin "
                    f"--rows (n - 1)-n [--seq n + 1] --json  (n = the row's ids; the file = ids + [one extra token])",
                    "ids_format": 'raw little-endian int32, no header (halogen_tools.py write_ids: struct.pack("<%di"))',
                    "env": [
                        "HALOGEN_ARCH=gfx1151",
                        f"HALOGEN_CHECKPOINT={CKPT}",
                        "HALOGEN_TOKENIZER=/tokenizer",
                        "HALOGEN_MODEL_ID=bench",
                        "HALOGEN_API_PORT=8731",
                        "HALOGEN_BIND=0.0.0.0",
                        "HALOGEN_PROMPT_CACHE=0",
                        "HALOGEN_PLD=0",
                        "HALOGEN_TEMPERATURE=0",
                        "HF_HUB_OFFLINE=1",
                        "TRANSFORMERS_VERBOSITY=error",
                        f"HALOGEN_NGRAM_TABLE={NGRAM}",
                        "HALOGEN_MATMUL_TUNING_FILE=/tmp/halogen-tune.plan",
                    ],
                },
            },
            **more,
        )
        if (
            self.timing[8] and self.timing[1024]
        ):  # the runs measured so far, never overwritten with nothing
            self.state["timing_points"] = {str(c): self.timing[c] for c in (8, 1024)}
        self.run_json.write_text(json.dumps(self.state, indent=1) + "\n")

    def main(self):
        self.prepare()
        if not self.state.get("learn", {}).get(
            "complete"
        ):  # a learn phase that ran to its end, or none yet
            self.learn()
        self.rows()
        return 1 if self.failures else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(REPO / "results/halogen"))
    ap.add_argument(
        "--work",
        default=str(REPO / "results/halogen/work"),
        help="the ids files and every run's files",
    )
    ap.add_argument(
        "--budget-seconds",
        type=float,
        default=90 * 60,
        help="rows in file order while they fit in this, from the driver's start (the learning runs too)",
    )
    ap.add_argument(
        "--max-rows",
        type=int,
        default=0,
        help="no more than this many rows (0: the corpus)",
    )
    ap.add_argument(
        "--max-seconds",
        type=float,
        default=0,
        help="start no new row past this run time (0: by the budget)",
    )
    ap.add_argument(
        "--timeout", type=float, default=900, help="one run's wall-clock limit"
    )
    ap.add_argument("--topk", type=int, default=200)
    ap.add_argument("--tokenizer", default=str(kld_ref.TOKENIZER))
    ap.add_argument("--corpus", default=str(kld_ref.CORPUS))
    ap.add_argument(
        "--stand-in",
        default="",
        help="a dry run's: a script answering like `podman run ... ppl`",
    )
    a = ap.parse_args()
    global STAND_IN
    STAND_IN = bool(a.stand_in)
    a.run_json, a.manifest, a.tool_log = (
        str(Path(a.out_dir) / f)
        for f in ("halogen-ppl-run.json", "halogen-ppl.manifest.tsv", "halogen-ppl.log")
    )
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    d = Driver(a)
    try:
        rc = d.main()
    except (
        Exception
    ) as e:  # the run's record says what happened, the tool log has the rest
        d.save(error=f"{type(e).__name__}: {e}")
        raise
    finally:
        d.close()
    return 143 if STOP else rc


if __name__ == "__main__":
    sys.exit(main())
