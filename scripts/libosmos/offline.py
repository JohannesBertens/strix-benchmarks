#!/usr/bin/env python3
"""Capture one full-vocabulary next-token distribution per saved prefix.

The resident helper loads weights once, creates a new sequence per request
and copies the logits at index n-2. The standalone q4x_kld fallback loads
the same model for every prefix. Both append one extra token and save an
osmosref record for the position just before it. The initial probes verify
causality and repeatability. Optional standalone controls must match exactly.
The top-200 JSONL and manifest are written incrementally.
"""

import argparse
import hashlib
import json
import math
import os
import select
import signal
import statistics
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts/common"))
import kld_ref  # noqa: E402

SRC = Path(os.environ.get("OSMOS_SRC", REPO / ".cache/libosmos-0312"))
PACK = Path(
    os.environ.get("OSMOS_PACK", Path.home() / "models/osmos/qwen4-35b-a3b-fp8")
)
NAME, SHAPE = "osmos-fp8", "q4x_kld"
DUMMY = 220  # " ": the extra token where a row has no continuation to take the real next one from
OTHER = 279  # " the": the probe's second extra token, should the real next one be DUMMY

CURRENT = None  # the q4x_kld child a signal is to reach: this driver's own, by the pid Popen holds
STOP = False


def on_signal(signum, _frame):
    global STOP
    STOP = True
    if CURRENT is not None and CURRENT.poll() is None:
        CURRENT.kill()


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def write_list(path, values):
    Path(path).write_text(
        ",".join(str(int(v)) for v in values) + ","
    )  # bench_read_list: "%ld," a token


MANIFEST_HEAD = (
    "index\tw\tp\toff\tn_ids\tn\textra_token\trc\tattempts\tseconds\tref\tsha256\targmax_id\tgen\t"
    "vocab_mass\ttop_mass\ttail_mass\tcollisions\tk\tactual_first_id\tactual_first\tlp_actual_first\t"
    "tool_line"
)


class Driver:
    def __init__(self, a):
        self.a = a
        self.tool, self.model, self.engram = Path(a.tool), Path(a.model), Path(a.engram)
        self.out, self.work = Path(a.out), Path(a.work)
        self.run_json, self.tool_log = Path(a.run_json), Path(a.tool_log)
        self.manifest = self.tool_log.with_suffix(".manifest.tsv")
        for p in (
            self.out.parent,
            self.work,
            self.run_json.parent,
            self.tool_log.parent,
        ):
            p.mkdir(parents=True, exist_ok=True)
        self.refs = self.work / "ref"
        self.refs.mkdir(exist_ok=True)
        self.tok = kld_ref.load_tokenizer(a.tokenizer)
        self.tok_vocab = self.tok.get_vocab_size()
        self.corpus = kld_ref.load_corpus(a.corpus)
        self.done = {}
        if self.out.exists():  # a resumed run: the rows already converted stand
            for line in self.out.open(encoding="utf-8"):
                if line.strip():
                    r = json.loads(line)
                    self.done[(r["w"], r["p"], r["off"])] = r
        self.state = (
            json.loads(self.run_json.read_text()) if self.run_json.exists() else {}
        )
        if "runs" not in self.state and self.state.get("rows_scored_this_run"):
            # a run recorded before the list was kept (the scored run): it is the first entry
            self.state["runs"] = [
                {
                    k: self.state.get(k)
                    for k in (
                        "rows_scored_this_run",
                        "seconds_this_run",
                        "seconds_per_start_this_run",
                        "failures",
                        "rows_not_reached",
                        "stopped_at",
                    )
                }
            ]
        self.seconds, self.failures = [], []
        self.t_start = time.monotonic()
        self.log = self.tool_log.open("a", encoding="utf-8")
        self.man = self.manifest.open("a", encoding="utf-8")
        if self.man.tell() == 0:
            self.man.write(MANIFEST_HEAD + "\n")
        self.jsonl = self.out.open("a", encoding="utf-8", buffering=1)

    def close(self):
        for f in (self.log, self.man, self.jsonl):
            f.close()

    def ref_of(self, row):
        return self.refs / f"w{row['w']:02d}-p{row['p']:02d}-off{row['off']}.ref"

    def next_token(self, row):
        """the corpus continuation's first token as an id (bench_kld.py's actual_first); None where there is none"""
        ids = (
            self.tok.encode(row["actual"], add_special_tokens=False).ids[:1]
            if row.get("actual")
            else []
        )
        return ids[0] if ids else None

    def invoke(self, i, row, extra, ref, ctx=None):
        """one q4x_kld invocation on corpus row `i` + the extra token: (rc, wall seconds, the tool's output).
        ctx: CTX other than n (the ctx probe's: what the forward's context changes)"""
        global CURRENT
        ids = [int(v) for v in row["ids"]] + [extra]
        n = len(ids)
        ids_path, mask_path = self.work / f"{i:04d}.ids", self.work / f"{i:04d}.mask"
        write_list(ids_path, ids)
        write_list(mask_path, [0] * (n - 1) + [1])
        if ref.exists():
            ref.unlink()
        env = {
            k: v
            for k, v in os.environ.items()
            if k
            not in (
                "MODEL",
                "ENGRAM",
                "OVERLAY",
                "CTX",
                "STREAM",
                "REF_OUT",
                "REF",
                "DUMP",
                "MASK",
                "NPU",
                "NPU_SHARE",
            )
        }  # q4x_kld's knobs: set here, none inherited
        env.update(
            MODEL=str(self.model),
            ENGRAM=str(self.engram),
            STREAM="1",
            CTX=str(ctx or n),
            REF_OUT=str(ref),
            MASK=str(mask_path),
        )
        cmd = [str(self.tool), str(n), str(n), str(ids_path)]
        t0 = time.monotonic()
        CURRENT = subprocess.Popen(
            cmd,
            cwd=self.tool.parent.parent,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            out, _ = CURRENT.communicate(timeout=self.a.timeout)
        except subprocess.TimeoutExpired:
            CURRENT.kill()
            out, _ = CURRENT.communicate()
            out += f"\n[driver] killed after {self.a.timeout} s\n"
        rc, CURRENT = CURRENT.returncode, None
        secs = time.monotonic() - t0
        self.log.write(
            f"[{NAME} i={i} w={row['w']} p={row['p']} off={row['off']} n_ids={n - 1} n={n} step={n} ctx={ctx or n} "
            f"extra={extra} rc={rc} {secs:.2f}s] $ {' '.join(cmd)}\n{out}"
        )
        self.log.flush()
        return rc, secs, out

    def invoke_twice(self, i, row, extra, ref):
        """invoke, with one more try when it fails (as every row's has)"""
        rc, secs, out = self.invoke(i, row, extra, ref)
        if rc != 0 and not STOP:
            print(f"[driver] i={i}: rc={rc}; retrying once", flush=True)
            rc, secs, out = self.invoke(i, row, extra, ref)
        return rc, secs, out

    def convert(self, row, ref, extra_id):
        """the osmosref of this protocol (one scored row) -> (the JSONL record, diagnostics)"""
        head, lps = kld_ref.read_osmosref(ref)
        if head["rows"] != 1 or head["n"] != len(row["ids"]) + 1:
            raise RuntimeError(
                f"{ref}: {head}, where this protocol writes rows 1 and n {len(row['ids']) + 1}"
            )
        rec, info = kld_ref.row_to_record(
            lps[0],
            (row["w"], row["p"], row["off"]),
            NAME,
            SHAPE,
            self.tok,
            self.a.topk,
            self.tok_vocab,
        )
        first = kld_ref.actual_first(self.tok, row)
        if first is not None:
            rec["actual_first"] = first
        info["lp_actual_first"] = (
            lps[0][extra_id] if extra_id is not None else None
        )  # by id: the corpus token's own
        return rec, info

    def finish(self, i, row, ref, secs, attempts, out_text, extra_id):
        """convert at once, append to the JSONL, a line to the manifest: the record"""
        rec, info = self.convert(row, ref, extra_id)
        self.jsonl.write(json.dumps(rec, ensure_ascii=False) + "\n")
        os.fsync(self.jsonl.fileno())
        self.done[(row["w"], row["p"], row["off"])] = rec
        self.seconds.append(secs)
        tool_line = next((l for l in out_text.splitlines() if l.startswith("ppl ")), "")
        self.man.write(
            f"{i}\t{row['w']}\t{row['p']}\t{row['off']}\t{len(row['ids'])}\t{len(row['ids']) + 1}\t"
            f"{extra_id if extra_id is not None else DUMMY}\t0\t{attempts}\t{secs:.2f}\t{ref}\t{sha256(ref)}\t"
            f"{info['argmax_id']}\t{json.dumps(rec['gen'], ensure_ascii=False)}\t{info['vocab_mass']:.9f}\t"
            f"{info['top_mass']:.9f}\t{rec['tail_mass']:.9f}\t{info['collisions']}\t{len(rec['dist'])}\t{extra_id}\t"
            f"{json.dumps(rec.get('actual_first'), ensure_ascii=False)}\t"
            f"{'' if info['lp_actual_first'] is None else round(info['lp_actual_first'], 6)}\t{json.dumps(tool_line)}\n"
        )
        self.man.flush()
        return rec

    def save(self, **more):
        self.state.update(
            {
                "rows_in_output": len(self.done),
                "rows_scored_this_run": len(self.seconds),
                "failures": self.failures,
                "stopped_by_signal": STOP,
                "seconds_this_run": time.monotonic() - self.t_start,
                "seconds_per_start_this_run": (
                    {
                        "min": min(self.seconds),
                        "median": statistics.median(self.seconds),
                        "mean": statistics.fmean(self.seconds),
                        "max": max(self.seconds),
                    }
                    if self.seconds
                    else None
                ),
                "out": str(self.out),
                "work": str(self.work),
                "tool_log": str(self.tool_log),
                "manifest": str(self.manifest),
                "topk": self.a.topk,
                "tokenizer": str(self.a.tokenizer),
                "invocation": {
                    "tool": str(self.tool),
                    "args": "n n <ids.txt>",
                    "MODEL": str(self.model),
                    "ENGRAM": str(self.engram),
                    "STREAM": "1",
                    "CTX": "n",
                    "MASK": "<n - 1 zeros, then a 1>",
                    "REF_OUT": "<an osmosref under work/ref>",
                },
            },
            **more,
        )
        self.run_json.write_text(json.dumps(self.state, indent=1) + "\n")

    def probe(self):
        """what a start costs: the first row three times - the extra token DUMMY, then the real next one twice. A causal
        row's log-probs read neither extra token (run 1 against run 2); a run repeats itself (run 2 against run 3)"""
        a, row = self.a, self.corpus[0]
        real = self.next_token(row)
        second = real if real not in (None, DUMMY) else OTHER
        print(
            f"[driver] probe: row 0 three times, extra tokens {DUMMY}, {second}, {second} (the real next one: {real})",
            flush=True,
        )
        runs = []
        for name, extra in (
            ("extra220", DUMMY),
            ("real", second),
            ("real-again", second),
        ):
            ref = self.refs / f"probe-i0000-{name}.ref"
            rc, secs, out = self.invoke_twice(0, row, extra, ref)
            if rc:
                raise RuntimeError(
                    f"probe run {name} failed: rc {rc} (see {self.tool_log})"
                )
            runs.append(
                {
                    "name": name,
                    "extra_token": extra,
                    "seconds": secs,
                    "ref": str(ref),
                    "sha256": sha256(ref),
                    "out": out,
                }
            )
            print(f"[driver] probe run {name}: {secs:.2f}s", flush=True)
        rows = [kld_ref.read_osmosref(r["ref"])[1][0] for r in runs]

        def compare(x, y):
            d = [abs(u - v) for u, v in zip(x, y) if u != v]
            return {"floats_differing": len(d), "max_abs_diff": max(d) if d else 0.0}

        invariant, repeat = compare(rows[0], rows[1]), compare(rows[1], rows[2])
        t = statistics.median(r["seconds"] for r in runs)
        n_all = len(self.corpus)
        n = (
            n_all
            if t <= a.load_limit
            else max(1, min(n_all, int(a.budget_seconds // t)))
        )
        self.state["probe"] = {
            "row": 0,
            "n": len(row["ids"]) + 1,
            "real_next_token": real,
            "vocab_compared": len(rows[0]),
            "seconds_per_start_median": t,
            "extra_token_invariance": invariant,  # run 1 against 2: another extra token, the same scored row
            "repeatability": repeat,  # run 2 against 3: the same input
        }
        self.state["decision"] = {
            "seconds_per_start": t,
            "load_limit_seconds": a.load_limit,
            "budget_seconds": a.budget_seconds,
            "all_rows": n == n_all,
            "rows_planned": n,
            "rows_in_corpus": n_all,
            "projected_seconds": t * n,
        }
        print(
            f"[driver] probe: extra-token invariance {invariant}, repeatability {repeat}, median {t:.2f} s a start",
            flush=True,
        )
        print(f"[driver] decision: {json.dumps(self.state['decision'])}", flush=True)
        if invariant["floats_differing"]:
            self.state["probe"]["runs"] = [
                {k: v for k, v in r.items() if k != "out"} for r in runs
            ]
            self.save(error="the extra token changed the scored row")
            raise RuntimeError(
                f"the extra token changed {invariant['floats_differing']} log-probabilities of the "
                "scored row: q4x_kld is not scoring the position this protocol assumes"
            )
        if (
            second == real
        ):  # the second run is row 0's, extra token and all, as every other row's
            ref0 = self.ref_of(row)
            os.replace(runs[1]["ref"], ref0)
            runs[1]["ref"] = str(ref0)
        self.state["probe"]["runs"] = [
            {k: v for k, v in r.items() if k != "out"} for r in runs
        ]
        self.save()
        if second == real and (row["w"], row["p"], row["off"]) not in self.done:
            rec = self.finish(0, row, ref0, runs[1]["seconds"], 1, runs[1]["out"], real)
            print(
                f"[driver] 1/{n} (the probe's second run) i=0 w={row['w']} p={row['p']} off={row['off']} "
                f"{runs[1]['seconds']:.2f}s gen={rec['gen']!r}",
                flush=True,
            )

    def rows(self):
        """the rows in file order, up to the decision's N: no new one past the time limit"""
        a = self.a
        n_planned = (
            a.max_rows or self.state["decision"]["rows_planned"]
        )  # --max-rows: fewer, or (a resumed run) more
        max_seconds = (
            a.max_seconds or self.state["decision"]["projected_seconds"] * 1.25 + 600
        )
        stopped_at = None
        for i in range(n_planned):
            row = self.corpus[i]
            key = (row["w"], row["p"], row["off"])
            if key in self.done:
                continue
            if STOP or time.monotonic() - self.t_start > max_seconds:
                stopped_at = i
                print(
                    f"[driver] no new row from {i} on ({'a signal' if STOP else f'{max_seconds:.0f} s run limit'})",
                    flush=True,
                )
                break
            real = self.next_token(row)
            extra = real if real is not None else DUMMY
            ref = self.ref_of(row)
            rc = secs = out_text = attempts = None
            for attempts in (1, 2):
                if STOP:
                    break
                rc, secs, out_text = self.invoke(i, row, extra, ref)
                if rc == 0 or attempts == 2 or len(self.failures) >= 2:
                    break  # a second try an invocation, while fewer than three rows have failed
                print(f"[driver] row {i}: attempt 1 rc={rc}; retrying", flush=True)
            if STOP:
                stopped_at = i
                print(f"[driver] interrupted at row {i}", flush=True)
                break
            if rc != 0:
                self.failures.append(
                    {
                        "index": i,
                        "key": list(key),
                        "rc": rc,
                        "seconds": secs,
                        "attempts": attempts,
                    }
                )
                last = out_text.strip().splitlines()[-1:] if out_text.strip() else []
                print(
                    f"[driver] row {i} FAILED rc={rc} after {attempts} attempt(s); last line: {last}",
                    flush=True,
                )
                self.save()
                if len(self.failures) >= 3:
                    stopped_at = i + 1
                    print("[driver] three rows failed: stopping", flush=True)
                    break
                continue
            rec = self.finish(i, row, ref, secs, attempts, out_text, real)
            tool_line = next(
                (l for l in out_text.splitlines() if l.startswith("ppl ")), ""
            )
            print(
                f"[driver] {i + 1}/{n_planned} i={i} w={row['w']} p={row['p']} off={row['off']} "
                f"n={len(row['ids']) + 1} {secs:.2f}s gen={rec['gen']!r} {tool_line}",
                flush=True,
            )
        not_reached = sum(
            1
            for r in self.corpus[:n_planned]
            if (r["w"], r["p"], r["off"]) not in self.done
        )
        self.save(
            rows_planned=n_planned,
            stopped_at=stopped_at,
            rows_not_reached=not_reached,
            max_seconds=max_seconds,
        )
        print(
            f"[driver] done: {len(self.done)} rows in {self.out}; planned {n_planned}, not reached {not_reached}, "
            f"failures {len(self.failures)}",
            flush=True,
        )

    def ctx_probe(self):
        """scored rows under another CTX than n, against the run's. q4x_rope: the plain rotation at a context at or below
        the model's native one, the model card's static YaRN past it (factor ctx / native) - at every position, so the
        served max_context (osmos.json: 1,048,576 = 4 x the native 262,144) is another model at 250 tokens than CTX=n"""
        a = self.a
        import score_kld as sb

        _, teacher, _ = sb.load_rows(str(REPO / "data/bf16/kld-bf16-raw.jsonl"))
        out_dir = self.work / "ctx-probe"
        out_dir.mkdir(exist_ok=True)
        results = []
        for ctx in (int(x) for x in a.ctx_probe.split(",")):
            for i in (int(x) for x in a.ctx_probe_rows.split(",")):
                row = self.corpus[i]
                base = self.ref_of(row)
                if not base.exists():
                    print(
                        f"[driver] ctx probe: row {i} has no scored osmosref - skipped",
                        flush=True,
                    )
                    continue
                real = self.next_token(row)
                ref = (
                    out_dir
                    / f"i{i:04d}-w{row['w']:02d}-p{row['p']:02d}-off{row['off']}-ctx{ctx}.ref"
                )
                rc, secs, out = self.invoke(
                    i, row, real if real is not None else DUMMY, ref, ctx
                )
                if rc:
                    results.append({"row": i, "ctx": ctx, "rc": rc, "seconds": secs})
                    print(
                        f"[driver] ctx probe: row {i} CTX={ctx} FAILED rc={rc}",
                        flush=True,
                    )
                    continue
                la = kld_ref.read_osmosref(base)[1][0]
                lb = kld_ref.read_osmosref(ref)[1][0]
                pa, pb = (math.exp(v) for v in la), (math.exp(v) for v in lb)
                ra, _ = self.convert(row, base, real)
                rb, _ = self.convert(row, ref, real)
                key = (row["w"], row["p"], row["off"])
                t = {key: teacher[key]} if key in teacher else {}
                k20 = {}
                for name, r in (("ctx_n", ra), (f"ctx_{ctx}", rb)):
                    k20[name] = (
                        sb.score_student(
                            t, {key: r}, topk=20, symmetric=True, tail_bucket=False
                        )["mean"]
                        if t
                        else None
                    )
                res = {
                    "row": i,
                    "key": list(key),
                    "n_ids": len(row["ids"]),
                    "ctx": ctx,
                    "seconds": secs,
                    "ref": str(ref),
                    "sha256": sha256(ref),
                    "vs_ctx_n": {
                        "floats_differing": sum(1 for x, y in zip(la, lb) if x != y),
                        "max_abs_logprob_diff": max(abs(x - y) for x, y in zip(la, lb)),
                        "kl_ctx_n_to_this": math.fsum(
                            p * (x - y) for p, x, y in zip(pa, la, lb) if p > 0
                        ),
                        "kl_this_to_ctx_n": math.fsum(
                            p * (y - x) for p, x, y in zip(pb, la, lb) if p > 0
                        ),
                        "argmax_ctx_n": ra["ids"][0],
                        "argmax_this": rb["ids"][0],
                        "gen_ctx_n": ra["gen"],
                        "gen_this": rb["gen"],
                        "p_argmax_ctx_n": math.exp(la[ra["ids"][0]]),
                        "p_argmax_this": math.exp(lb[rb["ids"][0]]),
                    },
                    "teacher_k20_lower_bound": k20,
                }
                results.append(res)
                v = res["vs_ctx_n"]
                print(
                    f"[driver] ctx probe: i={i} n={len(row['ids']) + 1} CTX={ctx} {secs:.1f}s: differs in "
                    f"{v['floats_differing']} floats, max |d logprob| {v['max_abs_logprob_diff']:.4f}, "
                    f"KL(n||{ctx}) {v['kl_ctx_n_to_this']:.5f}, argmax {v['gen_ctx_n']!r}->{v['gen_this']!r}, "
                    f"teacher k20: {k20}",
                    flush=True,
                )
                self.state["ctx_probe"] = results
                self.save()
        same = [r for r in results if "vs_ctx_n" in r]
        self.state["ctx_probe_summary"] = {
            "rows": len(same),
            "identical_to_ctx_n": sum(
                1 for r in same if r["vs_ctx_n"]["floats_differing"] == 0
            ),
            "argmax_changed": sum(
                1
                for r in same
                if r["vs_ctx_n"]["argmax_ctx_n"] != r["vs_ctx_n"]["argmax_this"]
            ),
            "mean_kl_ctx_n_to_this": statistics.fmean(
                r["vs_ctx_n"]["kl_ctx_n_to_this"] for r in same
            )
            if same
            else None,
            "teacher_k20_ctx_n": statistics.fmean(
                r["teacher_k20_lower_bound"]["ctx_n"]
                for r in same
                if r["teacher_k20_lower_bound"]["ctx_n"] is not None
            )
            if any(r["teacher_k20_lower_bound"]["ctx_n"] is not None for r in same)
            else None,
            "teacher_k20_other": statistics.fmean(
                v
                for r in same
                for k, v in r["teacher_k20_lower_bound"].items()
                if k != "ctx_n" and v is not None
            )
            if any(
                v is not None
                for r in same
                for k, v in r["teacher_k20_lower_bound"].items()
                if k != "ctx_n"
            )
            else None,
            "failures": [r for r in results if "vs_ctx_n" not in r],
        }
        self.save()
        print(
            f"[driver] ctx probe summary: {json.dumps(self.state['ctx_probe_summary'])}",
            flush=True,
        )

    def main(self):
        if "probe" not in self.state:
            self.probe()
        self.rows()
        if self.a.ctx_probe:
            self.ctx_probe()
        self.state.setdefault("runs", []).append(
            {  # this process's run: the scored run's record stays the first
                "rows_scored_this_run": len(self.seconds),
                "seconds_this_run": time.monotonic() - self.t_start,
                "seconds_per_start_this_run": (
                    {
                        "min": min(self.seconds),
                        "median": statistics.median(self.seconds),
                        "mean": statistics.fmean(self.seconds),
                        "max": max(self.seconds),
                    }
                    if self.seconds
                    else None
                ),
                "failures": self.failures,
                "rows_not_reached": self.state.get("rows_not_reached"),
                "ctx_probe": bool(self.a.ctx_probe),
            }
        )
        self.save()
        return 1 if self.failures else 0


class ResidentDriver(Driver):
    """Reuse the loaded model while preserving the original per-prefix file format."""

    def start_worker(self):
        global CURRENT
        self.temp_ref = self.work / "resident.ref"
        self.worker = CURRENT = subprocess.Popen(
            [
                self.a.resident,
                self.model,
                self.engram,
                str(self.capacity),
                self.temp_ref,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.log,
            text=True,
            bufsize=1,
        )

    def invoke(self, i, row, extra, ref, ctx=None):
        if ctx is not None:
            raise ValueError("use the single-sequence tool for context probes")
        if STOP:
            return 143, 0, "stopped"
        ids = [*row["ids"], extra]
        start = time.monotonic()
        worker = self.worker
        print(len(ids), *ids, file=worker.stdin, flush=True)
        if not select.select([worker.stdout], [], [], self.a.timeout)[0]:
            raise TimeoutError(f"resident worker stalled on prefix {i}")
        response = worker.stdout.readline().strip()
        if response != f"row {len(ids)}":
            raise RuntimeError(
                f"unexpected worker response {response!r} on {i}, see tool.log"
            )
        self.temp_ref.replace(ref)
        elapsed = time.monotonic() - start
        return 0, elapsed, response

    def save(self, **more):
        more["invocation"] = dict(
            tool=Path(self.a.resident).name,
            capacity=self.capacity,
            sequence="fresh for each prefix",
            stream=True,
            scored_row="n-2",
        )
        super().save(**more)

    def close(self):
        global CURRENT
        try:
            if hasattr(self, "worker"):
                if self.worker.poll() is None:
                    self.worker.stdin.close()
                try:
                    self.worker.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    self.worker.kill()
                    self.worker.wait()
                self.worker.stdout.close()
                CURRENT = None
        finally:
            super().close()

    def main(self):
        self.capacity = max(len(r["ids"]) for r in self.corpus) + 1
        if self.a.check_standalone:
            controls = self.work / "controls"
            controls.mkdir(exist_ok=True)
            longest = max(
                range(len(self.corpus)), key=lambda i: len(self.corpus[i]["ids"])
            )
            for i in sorted({0, longest}):
                row = self.corpus[i]
                token = self.next_token(row)
                ref = controls / self.ref_of(row).name
                rc, seconds, _ = Driver.invoke(
                    self, i, row, token if token is not None else DUMMY, ref
                )
                if rc:
                    raise RuntimeError(f"standalone validation failed for row {i}")
                print(f"[check] standalone row {i} took {seconds:.2f}s", flush=True)
            self.a.check_refs = controls
        self.start_worker()
        if self.a.check_refs:
            matches = {}
            for i, row in enumerate(self.corpus):
                ref = Path(self.a.check_refs) / self.ref_of(row).name
                if not ref.is_file():
                    continue
                probe = self.work / "comparison.ref"
                token = self.next_token(row)
                self.invoke(i, row, token if token is not None else DUMMY, probe)
                actual = sha256(probe)
                if actual != sha256(ref):
                    raise ValueError(
                        f"resident probabilities differ from standalone capture on row {i}"
                    )
                matches[str(i)] = actual
                print(f"[check] row {i} identical", flush=True)
            if not matches:
                raise ValueError("no standalone controls found")
            (self.out.parent / "equivalence.json").write_text(
                json.dumps(matches, indent=2) + "\n"
            )
        return super().main()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--out", required=True, help="the JSONL every converted row is appended to"
    )
    ap.add_argument(
        "--work",
        required=True,
        help="where the ids / mask / osmosref files go (the run directory/...)",
    )
    ap.add_argument("--run-json", required=True)
    ap.add_argument(
        "--tool-log", required=True, help="every invocation's output is appended here"
    )
    ap.add_argument("--tool", default=str(SRC / "bin/q4x_kld"))
    ap.add_argument("--model", default=str(PACK / "Qwen4-35B-A3B-FP8.gguf"))
    ap.add_argument(
        "--engram", default=str(PACK / "Qwen4-35B-A3B-engram-BF16.gguf_file")
    )
    ap.add_argument("--tokenizer", default=str(kld_ref.TOKENIZER))
    ap.add_argument("--corpus", default=str(kld_ref.CORPUS))
    ap.add_argument(
        "--load-limit",
        type=float,
        default=10.0,
        help="seconds a start; at most this, every row is scored",
    )
    ap.add_argument(
        "--budget-seconds",
        type=float,
        default=90 * 60,
        help="a slower start: the rows that fit in this",
    )
    ap.add_argument(
        "--max-rows",
        type=int,
        default=0,
        help="this many rows in file order (0: the decision's - its N, or all when a start is quick enough)",
    )
    ap.add_argument(
        "--max-seconds",
        type=float,
        default=0,
        help="start no new row past this run time (0: by the projection)",
    )
    ap.add_argument(
        "--timeout", type=float, default=900, help="one invocation's wall-clock limit"
    )
    ap.add_argument("--topk", type=int, default=200)
    ap.add_argument(
        "--ctx-probe",
        default="",
        help="a probe: CTX values (comma-separated) to score --ctx-probe-rows under, "
        "each against the run's CTX=n osmosref of that row and the teacher; no row is added to the JSONL",
    )
    ap.add_argument(
        "--ctx-probe-rows",
        default="0",
        help="the corpus rows (file order, comma-separated) of --ctx-probe",
    )
    ap.add_argument("--resident", type=Path, help="path to the resident KLD worker")
    ap.add_argument(
        "--check-refs",
        type=Path,
        help="require byte-identical standalone controls before capture",
    )
    ap.add_argument(
        "--check-standalone",
        action="store_true",
        help="verify the first and longest prefixes against the standalone tool",
    )
    a = ap.parse_args()
    if a.check_standalone and (not a.resident or a.check_refs):
        ap.error("--check-standalone needs --resident and no --check-refs")
    if a.check_refs and not a.resident:
        ap.error("--check-refs requires --resident")
    if a.resident and a.ctx_probe:
        ap.error("context probes need the standalone CLI")
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    d = ResidentDriver(a) if a.resident else Driver(a)
    try:
        rc = d.main()
    except (
        Exception
    ) as e:  # the run's record says what happened, the step log has the rest
        d.save(error=f"{type(e).__name__}: {e}")
        raise
    finally:
        d.close()
    return 143 if STOP else rc


if __name__ == "__main__":
    sys.exit(main())
