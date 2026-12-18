"""Client-timed finalist checks. Use benchmark.sh for lifecycle and telemetry."""

import hashlib
import json
import math
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from pathlib import Path
from statistics import median
from types import SimpleNamespace

from benchmark import BASE, extra
from tokenizers import Tokenizer
from trial_inputs import SIZES, TASKS, coding, grade, scaling

client = import_module("bench-speed")


def memory():
    values = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        field, amount, *_ = line.split()
        if field in ("MemAvailable:", "SwapFree:"):
            values[field[:-1]] = int(amount) * 1024
    for card in Path("/sys/class/drm").glob("card[0-9]*/device/mem_info_gtt_used"):
        values["gtt_used"] = int(card.read_text())
        values["vram_used"] = int(card.with_name("mem_info_vram_used").read_text())
    return values


def summarize(rows):
    elapsed = max(r["end"] for r in rows) - min(r["start"] for r in rows)
    window = max(r["last"] for r in rows) - min(r["first"] for r in rows)
    count = sum(r["output_tokens"] for r in rows)
    peak = max(sum(s["first"] <= r["first"] <= s["last"] for s in rows) for r in rows)
    return {
        "elapsed": elapsed,
        "decode": (count - len(rows)) / window,
        "end_to_end": count / elapsed,
        "peak": peak,
        "median_ttft": median(r["ttft"] for r in rows),
        "cached": sum(bool(r.get("cached")) for r in rows),
        "unknown": sum(r.get("cached") is None for r in rows),
    }


def percentile(values, p):
    return sorted(values)[math.ceil(len(values) * p) - 1]


def main(phase, engine, mode, model, directory):
    out = Path(directory)
    tokenizer = Tokenizer.from_file("data/tokenizer.json")
    args = SimpleNamespace(
        base=BASE, engine=engine, model=model, extra_json=extra(engine, mode)
    )
    origin = time.monotonic()
    stop = threading.Event()

    def sample():
        with (out / "memory.jsonl").open("x", buffering=1) as log:
            while not stop.is_set():
                print(
                    json.dumps({"seconds": time.monotonic() - origin, **memory()}),
                    file=log,
                )
                stop.wait(1)

    def wave(name, texts, limit, offset=0, expected=None):
        barrier = threading.Barrier(len(texts), timeout=120)

        def one(pair):
            lane, text = pair
            request = client.request(args, text, limit)
            body = json.loads(request.data)
            # Let coding answers finish normally. Cache probing uses the server cache.
            if phase == "coding":
                body.pop("ignore_eos", None)
            if phase in ("reuse", "reuse64") and engine == "halogen":
                body.update(cache_prompt=True, cache_persist=True)
            request.data = json.dumps(body).encode()
            row = {
                "lane": lane + offset,
                "limit": limit,
                "sha256": hashlib.sha256(text.encode()).hexdigest(),
            }
            barrier.wait()
            row["start"] = time.monotonic() - origin
            try:
                client.measure(request, row)
                row["first"] = row["start"] + row["ttft"]
                row["last"] = row["first"] + row["decode_wall"]
                if row["input_tokens"] != (
                    expected
                    or len(tokenizer.encode(text, add_special_tokens=False).ids)
                ):
                    raise ValueError(f"prompt length mismatch: {row['input_tokens']}")
                if (
                    name != "warmup"
                    and phase != "coding"
                    and row["output_tokens"] != limit
                ):
                    raise ValueError(f"short output: {row['output_tokens']}")
                if phase not in ("reuse", "reuse64") and row.get("cached"):
                    raise ValueError("unexpected cache reuse")
                if phase == "coding" and name != "warmup":
                    row["passed"] = grade(row["lane"], row["text"])
                else:
                    row["output_sha256"] = hashlib.sha256(
                        row.pop("text").encode()
                    ).hexdigest()
            except (OSError, ValueError, RuntimeError) as error:
                row["error"] = str(error)
            row["end"] = row["start"] + row.get(
                "wall_s", time.monotonic() - origin - row["start"]
            )
            return row

        with ThreadPoolExecutor(max_workers=len(texts)) as pool:
            rows = list(pool.map(one, enumerate(texts)))
        record = {"batch": name, "requests": rows}
        errors = [r["error"] for r in rows if "error" in r]
        if not errors:
            record.update(summarize(rows))
        with (out / "batches.jsonl").open("a") as log:
            print(json.dumps(record), file=log)
        if errors:
            raise ValueError(errors)
        print(
            name, len(rows), round(record["end_to_end"], 2), record["peak"], flush=True
        )

    thread = threading.Thread(target=sample, daemon=True)
    thread.start()
    try:
        wave("warmup", [client.WARMUP], 16)
        if phase == "coding":
            tasks = [coding(i) for i in range(len(TASKS))]
            for i, text in enumerate(tasks):
                wave("C1", [text], 512, i)
            wave("C8", tasks, 512)
        elif phase in ("scale1", "scale8"):
            single = phase == "scale1"
            sizes = list(SIZES)
            # Halogen reserves one shared 1,048,576-token pool.
            if engine == "halogen" and not single:
                sizes = [n for n in sizes if (n * 1024 + 2048) * 8 <= 1048576]
            for size, texts in scaling(tokenizer, 4 if single else 8, sizes).items():
                if single:
                    for lane, text in enumerate(texts):
                        wave(str(size), [text], 2048, lane, size * 1024)
                else:
                    wave(str(size), texts, 2048, expected=size * 1024)
        elif phase in ("reuse", "reuse64"):
            size = 64 if phase == "reuse64" else 16
            texts = scaling(tokenizer, 8, [size])[size]
            for label in ("cold", "repeat1", "repeat2"):
                wave(label, texts, 256, expected=size * 1024)
        elif phase == "soak":
            texts = scaling(tokenizer, 8, [4])[4]
            start = time.monotonic()
            n = 0
            while time.monotonic() - start < 300 or n < 10:
                wave(str(n), texts, 512, expected=4096)
                n += 1
        else:
            raise ValueError(phase)
    finally:
        stop.set()
        thread.join()


if __name__ == "__main__":
    main(*sys.argv[1:])
