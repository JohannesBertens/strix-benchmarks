"""Forward KL in nats. The held-out token is never fed before its prediction."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

FIXTURE = Path("data/nemochonk/quality-v2.jsonl")
DIGEST = "cdf8e9c4eac20fea55d832117bab109c57109405b3b22e0d04217413e42f8c95"
V = 262144


def windows():
    data = FIXTURE.read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("unexpected Nano fixture")
    return list(map(json.loads, data.splitlines()))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def rows(folder, w):
    path = folder / f"{w}.bin"
    if path.stat().st_size != 512 * V * 4:
        raise ValueError(f"incomplete window {path}")
    return np.memmap(path, dtype="<f4", mode="r", shape=(512, V))


def normalize(x):
    x = x.astype(np.float64)
    if not np.isfinite(x).all() or np.any(np.ptp(x, axis=1) == 0):
        raise ValueError("invalid logits")
    x -= x.max(axis=1, keepdims=True)
    x -= np.log(np.exp(x).sum(axis=1, keepdims=True))
    return x


def compare(a, b, targets, k=200):
    p, q = normalize(a), normalize(b)
    mass = np.exp(p)
    full = (mass * (p - q)).sum(axis=1)
    # Resolve boundary ties by vocabulary ID.
    top = []
    for row in p:
        cutoff = np.partition(row, -k)[-k]
        ids = np.flatnonzero(row >= cutoff)
        top.append(ids[np.argsort(-row[ids], kind="stable")[:k]])
    idx = np.arange(len(a))
    sel = (idx[:, None], np.array(top))
    pt, qt = p[sel], q[sel]
    coarse = (mass[sel] * (pt - qt)).sum(axis=1)
    target_p, target_q = p[idx, targets], q[idx, targets]
    same = sel[1][:, 0] == q.argmax(axis=1)
    confident = pt[:, 0] - pt[:, 1] >= 2
    p[sel] = q[sel] = -np.inf

    def tail(x):
        m = x.max(axis=1)
        return m + np.log(np.exp(x - m[:, None]).sum(axis=1))

    lp, lq = tail(p), tail(q)
    coarse += np.exp(lp) * (lp - lq)
    if (coarse < -1e-10).any() or (coarse > full + 1e-10).any():
        raise ValueError("KL partition invariant")
    stats = np.column_stack(
        (full, coarse, same, confident, confident & ~same, -target_p, -target_q)
    )
    return stats, sel[1], pt, lp


def summary(stats):
    full, coarse, same, confident, flips, ref, student = stats.T
    return {
        "positions": len(stats),
        "full_kl": float(full.mean()),
        "top200_tail_kl": float(coarse.mean()),
        "top1": float(same.mean()),
        "confident": int(confident.sum()),
        "confident_flips": int(flips.sum()),
        "reference_ppl": float(np.exp(ref.mean())),
        "ppl": float(np.exp(student.mean())),
    }


def score(ref, student, out, selected=None):
    results, parts = [], []
    for r in windows():
        w = r["w"]
        x, y = rows(ref, w), rows(student, w)
        targets = np.array(r["ids"])[r["positions"]]
        blocks = []
        with ThreadPoolExecutor(max_workers=5) as pool:
            jobs = []
            for i in range(0, 512, 16):
                s = slice(i, i + 16)
                jobs.append((i, pool.submit(compare, x[s], y[s], targets[s])))
        for i, job in jobs:
            stats, ids, lp, tail = job.result()
            blocks.append(stats)
            if selected is not None:
                for j in range(len(stats)):
                    selected.write(
                        json.dumps(
                            {
                                "w": w,
                                "pos": r["positions"][i + j],
                                "ids": ids[j].tolist(),
                                "lp": lp[j].tolist(),
                                "tail": float(tail[j]),
                                "target_lp": -float(stats[j, 5]),
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
        stats = np.vstack(blocks)
        parts.append(stats)
        results.append(dict(w=w, **summary(stats)))
        print(student.name, w, results[-1]["full_kl"], flush=True)
    report = dict(**summary(np.vstack(parts)), windows=results, fixture_sha256=DIGEST)
    samples = np.random.default_rng(0).integers(20, size=(10000, 20))
    for key in ("full_kl", "top200_tail_kl"):
        means = np.array([r[key] for r in results])[samples].mean(axis=1)
        report[key + "_ci95"] = np.quantile(means, [0.025, 0.975]).tolist()
    out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report
