#!/usr/bin/env python3
"""Score KLD student JSONL logs against a canonical BF16 teacher and same-weights noise floor.

Adapted from the December 11 BF16 reference scorer in llama-strix.
Extends it with explicit `--teacher`, `--floor`, repeated `--student name=path`, per-student
matched `n` and matched-position paired deltas vs the noise floor, automatic high-k + tail
tightening (`k=200 + tail` where available, `k=50 + tail` for k=50 logs, plus highest common
high-k comparisons), and `--positions-file` / `--common-positions-file` to restrict every student
to one identical position set (e.g. the 294 libosmos positions) for apples-to-apples cross-engine
comparison.
"""

import argparse
import json
import math
import random
import sys
from pathlib import Path

TEACHER_DEFAULT = "data/bf16/kld-bf16-raw.jsonl"
FLOOR_DEFAULT = "data/bf16/kld-bf16-noisefloor-raw.jsonl"


def load_rows(path, allowed_keys=None):
    rows = {}
    name = None
    max_k = 0
    for line in Path(path).open(encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        if name is None and r.get("name"):
            name = r["name"]
        if "dist" in r and len(r["dist"]) >= 2:
            key = (r["w"], r["p"], r["off"])
            if allowed_keys is not None and key not in allowed_keys:
                continue
            rows[key] = r
            if len(r["dist"]) > max_k:
                max_k = len(r["dist"])
    return name or Path(path).stem, rows, max_k


def load_position_keys(path):
    """Load `(w, p, off)` position keys from a JSONL file (either a student log or a key-only JSONL)."""
    keys = set()
    for line in Path(path).open(encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        if "dist" in r and len(r["dist"]) < 2:
            continue
        keys.add((r["w"], r["p"], r["off"]))
    return keys


def parse_student_spec(spec):
    if "=" in spec:
        label, path = spec.split("=", 1)
        label = label.strip()
        path = path.strip()
        if not label or not path:
            raise ValueError(
                f"invalid --student spec {spec!r}; expected name=path or path"
            )
        return label, path
    return None, spec


def quantile(sorted_vals, q):
    if not sorted_vals:
        return float("nan")
    idx = q * (len(sorted_vals) - 1)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return sorted_vals[lo]
    frac = idx - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def score_student(
    teacher_rows,
    student_rows,
    topk=20,
    symmetric=True,
    tail_bucket=False,
    decided_margin=2.0,
):
    per_pos = {}
    per_window = {}
    missing = 0
    agree = 0
    decided_total = 0
    decided_flips = 0
    rank_sum = 0
    rank_n = 0
    rank_absent = 0
    ce_sum = 0.0
    t_tail_mass_sum = 0.0

    for key, t in teacher_rows.items():
        s = student_rows.get(key)
        if not s:
            continue
        t_sorted = sorted(t["dist"].items(), key=lambda kv: -kv[1])
        s_sorted_full = sorted(s["dist"].items(), key=lambda kv: -kv[1])
        s_sorted = s_sorted_full[:topk] if symmetric else s_sorted_full
        s_dict = dict(s_sorted)
        s_floor = s_sorted[-1][1]

        t_slice = t_sorted[:topk]
        kl = 0.0
        t_mass = 0.0
        for tok, tlp in t_slice:
            tp = math.exp(tlp)
            t_mass += tp
            slp = s_dict.get(tok)
            if slp is None:
                slp = s_floor
                missing += 1
            kl += tp * (tlp - slp)

        t_tail = max(0.0, 1.0 - t_mass)
        t_tail_mass_sum += t_tail
        if tail_bucket:
            s_mass = sum(math.exp(slp) for _, slp in s_sorted)
            s_tail = max(1e-12, 1.0 - s_mass)
            if t_tail > 1e-12:
                kl += t_tail * math.log(t_tail / s_tail)

        per_pos[key] = kl
        per_window.setdefault(key[0], []).append(kl)

        t_top1, t_lp1 = t_sorted[0]
        t_lp2 = t_sorted[1][1]
        s_top1 = s_sorted[0][0]
        same_top1 = t_top1 == s_top1
        agree += int(same_top1)

        if (t_lp1 - t_lp2) >= decided_margin:
            decided_total += 1
            if not same_top1:
                decided_flips += 1

        s_lp1 = s_dict.get(t_top1)
        if s_lp1 is None:
            rank_absent += 1
            s_lp1 = s_floor
        else:
            rank_sum += [tok for tok, _ in s_sorted].index(t_top1) + 1
            rank_n += 1
        ce_sum += t_lp1 - s_lp1

    vals = sorted(per_pos.values())
    n = len(vals)
    if n == 0:
        raise ValueError("0 matched positions between teacher and student")
    windows = sorted(per_window)
    w_means = {w: sum(per_window[w]) / len(per_window[w]) for w in windows}
    w_list = [w_means[w] for w in windows]

    rng = random.Random(0)
    boot = sorted(
        sum(rng.choice(w_list) for _ in w_list) / len(w_list) for _ in range(10000)
    )

    return {
        "positions": n,
        "windows": len(windows),
        "topk": topk,
        "symmetric": symmetric,
        "tail_bucket": tail_bucket,
        "mean": sum(vals) / n,
        "median": quantile(vals, 0.50),
        "p95": quantile(vals, 0.95),
        "p99": quantile(vals, 0.99),
        "max": vals[-1],
        "missing": missing,
        "ci95": [boot[249], boot[9749]],
        "top1": agree / n,
        "decided_flips": decided_flips,
        "decided_total": decided_total,
        "decided_flip_rate": decided_flips / decided_total if decided_total else 0.0,
        "teacher_top1_mean_rank": rank_sum / rank_n if rank_n else None,
        "teacher_top1_absent": rank_absent,
        "teacher_top1_logp_gap": ce_sum / n,
        "mean_teacher_tail_mass": t_tail_mass_sum / n,
        "per_pos": per_pos,
        "per_window": per_window,
    }


def paired_delta_vs_floor(res, floor_res):
    shared_keys = set(res["per_pos"]) & set(floor_res["per_pos"])
    if not shared_keys:
        raise ValueError("0 shared positions between student and floor")
    by_win = {}
    for k in shared_keys:
        by_win.setdefault(k[0], []).append(res["per_pos"][k] - floor_res["per_pos"][k])
    w_diffs = [sum(v) / len(v) for _, v in sorted(by_win.items())]
    mean_diff = sum(
        res["per_pos"][k] - floor_res["per_pos"][k] for k in shared_keys
    ) / len(shared_keys)
    student_matched_mean = sum(res["per_pos"][k] for k in shared_keys) / len(
        shared_keys
    )
    floor_matched_mean = sum(floor_res["per_pos"][k] for k in shared_keys) / len(
        shared_keys
    )
    rng = random.Random(0)
    boot = sorted(
        sum(rng.choice(w_diffs) for _ in w_diffs) / len(w_diffs) for _ in range(10000)
    )
    return {
        "shared_positions": len(shared_keys),
        "shared_windows": len(w_diffs),
        "floor_matched_mean": floor_matched_mean,
        "delta_mean": mean_diff,
        "delta_ci95": [boot[249], boot[9749]],
        "ratio": student_matched_mean / floor_matched_mean
        if floor_matched_mean > 0
        else float("inf"),
    }


def strip_per_pos(d):
    return {k: v for k, v in d.items() if k not in ("per_pos", "per_window")}


def evaluate_suite(
    teacher_path,
    floor_path,
    student_specs,
    topk=20,
    tail_bucket=False,
    positions_file=None,
    title=None,
):
    allowed_keys = load_position_keys(positions_file) if positions_file else None
    t_name, t_rows, t_max_k = load_rows(teacher_path, allowed_keys=allowed_keys)
    f_name, f_rows, f_max_k = load_rows(floor_path, allowed_keys=allowed_keys)

    # Always score the floor first (avoid duplicate if already in student_specs)
    floor_resolved = str(Path(floor_path).resolve())
    entries = [("bf16-ub128", floor_path, f_name, f_rows, f_max_k, True)]
    for label, sp in student_specs:
        if str(Path(sp).resolve()) == floor_resolved:
            if label:
                entries[0] = (label, floor_path, f_name, f_rows, f_max_k, True)
            continue
        s_name, s_rows, s_max_k = load_rows(sp, allowed_keys=allowed_keys)
        entries.append((label or s_name, sp, s_name, s_rows, s_max_k, False))

    results = []
    floor_sym = None
    for disp_name, sp, raw_name, s_rows, s_max_k, is_floor in entries:
        res = score_student(
            t_rows, s_rows, topk=topk, symmetric=True, tail_bucket=tail_bucket
        )
        res["name"] = disp_name
        res["raw_name"] = raw_name
        res["path"] = sp
        res["max_k"] = s_max_k
        res["is_floor"] = is_floor
        if is_floor:
            floor_sym = res
        results.append(res)

    for res in results:
        res["vs_floor"] = paired_delta_vs_floor(res, floor_sym)

    # High-k + explicit tail tightening for every student with max_k > topk
    highk_entries = [e for e in entries if e[4] > topk]
    native_highk = []
    floor_highk_cache = {}
    for disp_name, sp, raw_name, s_rows, s_max_k, is_floor in highk_entries:
        k = min(t_max_k, s_max_k)
        if k not in floor_highk_cache:
            floor_highk_cache[k] = (
                score_student(
                    t_rows, f_rows, topk=k, symmetric=True, tail_bucket=False
                ),
                score_student(t_rows, f_rows, topk=k, symmetric=True, tail_bucket=True),
            )
        f_nob, f_tb = floor_highk_cache[k]
        r_nob = score_student(t_rows, s_rows, topk=k, symmetric=True, tail_bucket=False)
        r_tb = score_student(t_rows, s_rows, topk=k, symmetric=True, tail_bucket=True)
        r_nob["vs_floor"] = paired_delta_vs_floor(r_nob, f_nob)
        r_tb["vs_floor"] = paired_delta_vs_floor(r_tb, f_tb)
        native_highk.append(
            {
                "name": disp_name,
                "path": sp,
                "k": k,
                "is_floor": is_floor,
                "no_tail": strip_per_pos(r_nob),
                "with_tail": strip_per_pos(r_tb),
            }
        )
    native_highk_by_name = {h["name"]: h for h in native_highk}

    # Common high-k tiers: highest common k across ALL high-k students, and k=200 across all k>=200 students
    common_highk_tiers = {}
    if len(highk_entries) >= 2:
        tier_ks = []
        min_highk = min(min(t_max_k, e[4]) for e in highk_entries)
        tier_ks.append(min_highk)
        k200_entries = [e for e in highk_entries if min(t_max_k, e[4]) >= 200]
        if len(k200_entries) >= 2 and 200 not in tier_ks:
            tier_ks.append(200)
        for tk in tier_ks:
            eligible = [e for e in highk_entries if min(t_max_k, e[4]) >= tk]
            f_nob = score_student(
                t_rows, f_rows, topk=tk, symmetric=True, tail_bucket=False
            )
            f_tb = score_student(
                t_rows, f_rows, topk=tk, symmetric=True, tail_bucket=True
            )
            tier_rows = []
            for disp_name, sp, raw_name, s_rows, s_max_k, is_floor in eligible:
                r_nob = score_student(
                    t_rows, s_rows, topk=tk, symmetric=True, tail_bucket=False
                )
                r_tb = score_student(
                    t_rows, s_rows, topk=tk, symmetric=True, tail_bucket=True
                )
                r_nob["vs_floor"] = paired_delta_vs_floor(r_nob, f_nob)
                r_tb["vs_floor"] = paired_delta_vs_floor(r_tb, f_tb)
                tier_rows.append(
                    {
                        "name": disp_name,
                        "path": sp,
                        "k": tk,
                        "is_floor": is_floor,
                        "no_tail": strip_per_pos(r_nob),
                        "with_tail": strip_per_pos(r_tb),
                    }
                )
            tier_rows.sort(key=lambda r: r["with_tail"]["mean"])
            common_highk_tiers[f"k{tk}"] = tier_rows

    # Attach native high-k summary to each primary row for table display
    for res in results:
        hk = native_highk_by_name.get(res["name"])
        if hk:
            res["highk_summary"] = {
                "k": hk["k"],
                "mean_no_tail": hk["no_tail"]["mean"],
                "mean_with_tail": hk["with_tail"]["mean"],
                "ci95_with_tail": hk["with_tail"]["ci95"],
            }
        else:
            res["highk_summary"] = None

    results.sort(key=lambda r: r["mean"])
    native_highk.sort(key=lambda h: (h["k"], h["with_tail"]["mean"]))

    return {
        "title": title
        or ("Common position set" if positions_file else "Full matched positions"),
        "teacher": teacher_path,
        "teacher_name": t_name,
        "teacher_positions": len(t_rows),
        "floor": floor_path,
        "floor_name": f_name,
        "positions_file": positions_file,
        "positions_file_count": len(allowed_keys) if allowed_keys is not None else None,
        "topk": topk,
        "tail_bucket": tail_bucket,
        "decided_total_floor": floor_sym["decided_total"],
        "floor_positions": floor_sym["positions"],
        "symmetric_topk": [strip_per_pos(r) for r in results],
        "native_highk": native_highk,
        "common_highk_tiers": common_highk_tiers,
    }


def format_suite(suite):
    lines = []
    lines.append(f"=== {suite['title']} ===")
    lines.append(
        f"Teacher: {suite['teacher']} ({suite['teacher_name']}, valid positions={suite['teacher_positions']})"
    )
    lines.append(
        f"Noise floor: {suite['floor']} ({suite['floor_name']}, same BF16 GGUF -ub 128 vs canonical -ub 512)"
    )
    if suite["positions_file"]:
        lines.append(
            f"Positions filter: {suite['positions_file']} ({suite['positions_file_count']} positions)"
        )
    mode = f"symmetric top-{suite['topk']} {'+ tail' if suite['tail_bucket'] else 'lower bound'}"
    lines.append(
        f"Scoring: {mode} (teacher & student truncated to top-{suite['topk']}; missing tokens clamped to student's {suite['topk']}th logprob)"
    )
    lines.append(
        f"Decided-position threshold: teacher (lp1 - lp2) >= 2.0 nats "
        f"(floor n={suite['decided_total_floor']}/{suite['floor_positions']})"
    )
    lines.append("")

    plus = "" if suite["tail_bucket"] else "+"
    hdr = (
        f"{'student':<24s} {'n':>4s} {'w':>2s} {'mean':>8s} {'95% CI':>17s} "
        f"{'med':>7s} {'p95':>7s} {'p99':>7s} {'max':>7s} "
        f"{'top1':>7s} {'decided_flip':>15s} {'Δfloor (paired 95% CI)':>26s} {'xFloor':>6s} {'high-k+tail':>14s}"
    )
    lines.append(hdr)
    lines.append("-" * len(hdr))
    for r in suite["symmetric_topk"]:
        vf = r["vs_floor"]
        ci = f"[{r['ci95'][0]:.4f},{r['ci95'][1]:.4f}]"
        d_str = f"{vf['delta_mean']:+.4f} [{vf['delta_ci95'][0]:+.4f},{vf['delta_ci95'][1]:+.4f}]"
        df_str = f"{r['decided_flips']:2d}/{r['decided_total']:3d} ({100 * r['decided_flip_rate']:4.2f}%)"
        hk = r.get("highk_summary")
        hk_str = f"k{hk['k']}:{hk['mean_with_tail']:.4f}" if hk else "-"
        lines.append(
            f"{r['name']:<24s} {r['positions']:4d} {r['windows']:2d} {r['mean']:7.4f}{plus} {ci:>17s} "
            f"{r['median']:7.4f} {r['p95']:7.4f} {r['p99']:7.4f} {r['max']:7.4f} "
            f"{100 * r['top1']:6.2f}% {df_str:>15s} {d_str:>26s} {vf['ratio']:5.2f}x {hk_str:>14s}"
        )

    if suite["native_highk"]:
        lines.append("")
        lines.append(
            "High-k + explicit tail-bucket tightening (every student with >20 logged tokens, at its native max k):"
        )
        hk_hdr = (
            f"{'student':<24s} {'k':>3s} {'n':>4s} {'no_tail':>8s} {'+tail':>8s} {'+tail 95% CI':>17s} "
            f"{'med':>7s} {'p95':>7s} {'p99':>7s} {'max':>7s} {'Δfloor+tail (95% CI)':>26s} {'xFloor':>6s}"
        )
        lines.append(hk_hdr)
        lines.append("-" * len(hk_hdr))
        for h in suite["native_highk"]:
            nt = h["no_tail"]
            wt = h["with_tail"]
            vf = wt["vs_floor"]
            ci = f"[{wt['ci95'][0]:.4f},{wt['ci95'][1]:.4f}]"
            d_str = f"{vf['delta_mean']:+.4f} [{vf['delta_ci95'][0]:+.4f},{vf['delta_ci95'][1]:+.4f}]"
            lines.append(
                f"{h['name']:<24s} {h['k']:3d} {wt['positions']:4d} {nt['mean']:7.4f}+ {wt['mean']:8.4f} {ci:>17s} "
                f"{wt['median']:7.4f} {wt['p95']:7.4f} {wt['p99']:7.4f} {wt['max']:7.4f} {d_str:>26s} {vf['ratio']:5.2f}x"
            )

    for tier_name, tier_rows in suite["common_highk_tiers"].items():
        tk = tier_rows[0]["k"]
        lines.append("")
        lines.append(
            f"Highest common high-k tier: k={tk} + tail (all {len(tier_rows)} students with >= {tk} tokens):"
        )
        t_hdr = (
            f"{'student':<24s} {'n':>4s} {'no_tail':>8s} {'+tail':>8s} {'+tail 95% CI':>17s} "
            f"{'med':>7s} {'p95':>7s} {'p99':>7s} {'max':>7s} {'Δfloor+tail (95% CI)':>26s} {'xFloor':>6s}"
        )
        lines.append(t_hdr)
        lines.append("-" * len(t_hdr))
        for h in tier_rows:
            nt = h["no_tail"]
            wt = h["with_tail"]
            vf = wt["vs_floor"]
            ci = f"[{wt['ci95'][0]:.4f},{wt['ci95'][1]:.4f}]"
            d_str = f"{vf['delta_mean']:+.4f} [{vf['delta_ci95'][0]:+.4f},{vf['delta_ci95'][1]:+.4f}]"
            lines.append(
                f"{h['name']:<24s} {wt['positions']:4d} {nt['mean']:7.4f}+ {wt['mean']:8.4f} {ci:>17s} "
                f"{wt['median']:7.4f} {wt['p95']:7.4f} {wt['p99']:7.4f} {wt['max']:7.4f} {d_str:>26s} {vf['ratio']:5.2f}x"
            )

    lines.append("")
    lines.append(f"Tail-free companion metrics (symmetric top-{suite['topk']}):")
    lines.append(
        f"{'student':<24s} {'n':>4s} {'miss':>6s} {'mean_rank':>10s} {'top1_absent':>12s} {'top1_logp_gap':>14s}"
    )
    for r in suite["symmetric_topk"]:
        mr = (
            f"{r['teacher_top1_mean_rank']:10.3f}"
            if r["teacher_top1_mean_rank"] is not None
            else f"{'nan':>10s}"
        )
        lines.append(
            f"{r['name']:<24s} {r['positions']:4d} {r['missing']:6d} {mr} "
            f"{r['teacher_top1_absent']:12d} {r['teacher_top1_logp_gap']:14.4f}"
        )

    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "--teacher",
        default=TEACHER_DEFAULT,
        help="canonical teacher JSONL (default: %(default)s)",
    )
    ap.add_argument(
        "--floor",
        default=FLOOR_DEFAULT,
        help="same-weights noise-floor JSONL (default: %(default)s)",
    )
    ap.add_argument(
        "--student",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help="student log as name=path (or path); repeatable. Required.",
    )
    ap.add_argument(
        "--topk",
        type=int,
        default=20,
        help="primary symmetric top-k truncation (default: 20)",
    )
    ap.add_argument(
        "--tail-bucket",
        action="store_true",
        help="include explicit tail bucket in primary table",
    )
    ap.add_argument(
        "--positions-file",
        default=None,
        help="restrict teacher, floor, and every student to the (w, p, off) positions in this JSONL file",
    )
    ap.add_argument(
        "--common-positions-file",
        default=None,
        help="run an additional second pass restricting every student to the positions in this JSONL file",
    )
    ap.add_argument(
        "--json-out",
        default=None,
        help="write full machine-readable results to this JSON file",
    )
    args = ap.parse_args()

    if args.student:
        student_specs = [parse_student_spec(s) for s in args.student]
    else:
        ap.error("provide --student NAME=PATH")

    primary = evaluate_suite(
        args.teacher,
        args.floor,
        student_specs,
        topk=args.topk,
        tail_bucket=args.tail_bucket,
        positions_file=args.positions_file,
        title="Common position set"
        if args.positions_file
        else "Full matched positions (every student on all its matched rows)",
    )
    output_blocks = [format_suite(primary)]

    common = None
    if args.common_positions_file:
        common = evaluate_suite(
            args.teacher,
            args.floor,
            student_specs,
            topk=args.topk,
            tail_bucket=args.tail_bucket,
            positions_file=args.common_positions_file,
            title=f"Common position set ({Path(args.common_positions_file).name})",
        )
        output_blocks.append("")
        output_blocks.append(format_suite(common))

    text = "\n".join(output_blocks) + "\n"
    sys.stdout.write(text)

    if args.json_out:
        payload = (
            primary
            if common is None
            else {
                "teacher": args.teacher,
                "floor": args.floor,
                "topk": args.topk,
                "full_matched": primary,
                "common_positions": common,
            }
        )
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
