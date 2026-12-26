#!/usr/bin/env python3
"""CPU-only integration test. Start a fake llama.cpp process via the real runner."""

import json
import os
import struct
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"data":[{"id":"test-only"}]}')

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if hasattr(self.server, "requests"):
            self.server.requests.append((self.path, req))
        self.send_response(200)
        self.end_headers()
        n = req["max_tokens"]
        if n == 128 and os.getenv("TEST_RUN") == "incomplete":
            n = 73
        cached = n == 512 or os.getenv("TEST_RUN") == "cached"
        usage = {
            "prompt_tokens": 42,
            "prompt_tokens_details": {"cached_tokens": 3 if cached else 0},
            "completion_tokens": n,
            "prompt_tokens_per_second": 42,
            "completion_tokens_per_second": 10,
        }
        if req.get("stream"):
            for _ in range(2):
                choice = (
                    {"delta": {"content": "ok"}}
                    if "messages" in req
                    else {"text": "ok"}
                )
                event = {"choices": [choice], "usage": usage}
                self.wfile.write(b"data: " + json.dumps(event).encode() + b"\n\n")
                time.sleep(0.01)
            self.wfile.write(b"data: [DONE]\n")
        else:
            lp = {"top_logprobs": [{str(i): -3 for i in range(20)}]}
            self.wfile.write(
                json.dumps(
                    {"choices": [{"text": "0", "logprobs": lp}], "usage": usage}
                ).encode()
            )


def check_smu_limits():
    from benchmark import smu_limits

    with TemporaryDirectory() as work:
        root = Path(work)
        assert smu_limits(root) == ({}, None)
        version = root / "pm_table_version"
        table = root / "pm_table"
        data = bytearray(0xE50)
        struct.pack_into("<8f", data, 0, 115, 11, 155, 12, 135, 13, 65, 14)
        struct.pack_into("<f", data, 0x58, 97)
        table.write_bytes(data)
        version.write_bytes(struct.pack("<I", 0x64010C))
        assert smu_limits(root) == ({}, None)
        version.write_bytes(struct.pack("<I", 0x64020C))
        limits, temp = smu_limits(root)
        assert limits == {
            "stapm": 115,
            "fast_ppt": 155,
            "slow_ppt": 135,
            "apu_slow_ppt": 65,
        }
        assert temp == 97
        struct.pack_into("<f", data, 0x18, float("nan"))
        table.write_bytes(data)
        assert smu_limits(root)[0]["apu_slow_ppt"] is None
        table.write_bytes(data[:-1])
        assert smu_limits(root) == ({}, None)


def check_clients(root):
    # Exercise every HTTP adapter without invoking an engine launcher.
    from benchmark import NEMO, NEMO_PROFILES, VERSIONS, extra, rows
    from unittest.mock import patch

    with (
        ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server,
        TemporaryDirectory() as work,
    ):
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            for engine in (*VERSIONS, "flash"):
                server.requests = []
                dest = Path(work) / engine
                dest.mkdir()
                subprocess.run(
                    [
                        sys.executable,
                        "scripts/common/bench-speed.py",
                        dest,
                        "--engine",
                        engine,
                        "--repeat",
                        "1",
                        "--base",
                        f"http://127.0.0.1:{server.server_port}",
                        "--extra-json",
                        json.dumps(extra(engine, "mtp")),
                    ],
                    cwd=root,
                    check=True,
                )
                assert len(rows(dest / "warmup.jsonl")) == 1
                samples = rows(dest / "speed.jsonl")
                assert len(samples) == 6
                assert all(row["text"] == "okok" for row in samples)
                assert [req["max_tokens"] for _, req in server.requests] == [16] + [
                    128
                ] * len(samples)
                chat = engine in (
                    "flash",
                    "libosmos",
                    "loom",
                    "fastasfuck",
                    "strix-qwen4",
                    "brane",
                )
                route = "/v1/chat/completions" if chat else "/v1/completions"
                for path, req in server.requests:
                    assert path == route and req["stream"], (engine, path)
                    assert ("messages" in req) == chat
                    assert req["stream_options"]["include_usage"]
                    if engine == "flash":
                        assert req["reasoning_effort"] == "low" and req["top_k"] == 1
                        assert "<|im_" not in req["messages"][0]["content"]
                    if engine == "crucible":
                        assert req["spec"] == 7 and "cache_persist" not in req
                    if engine == "libosmos":
                        assert req["chat_template_kwargs"]["enable_thinking"] is False
            for profile, (engine, _, _) in NEMO_PROFILES.items():
                with patch.dict(os.environ, NEMO_PROFILE=profile):
                    server.requests = []
                    dest = Path(work) / f"nano-{profile}"
                    dest.mkdir()
                    subprocess.run(
                        [
                            sys.executable,
                            "scripts/common/bench-speed.py",
                            dest,
                            "--engine",
                            engine,
                            "--model",
                            NEMO,
                            "--repeat",
                            "1",
                            "--short",
                            "--base",
                            f"http://127.0.0.1:{server.server_port}",
                            "--extra-json",
                            json.dumps(extra(engine, "mtp")),
                        ],
                        cwd=root,
                        check=True,
                    )
                    assert len(server.requests) == 3
                    for path, req in server.requests:
                        assert path == "/v1/chat/completions"
                        assert req["model"] == NEMO and req["reasoning_effort"] == "low"
                        assert "<|im_" not in req["messages"][0]["content"]
                    assert all(
                        r["model"] == NEMO and r["prompt_sha256"]
                        for r in rows(dest / "speed.jsonl")
                    )
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    if "-m" in sys.argv:
        ThreadingHTTPServer.request_queue_size = 32
        ThreadingHTTPServer(("127.0.0.1", 18088), Handler).serve_forever()
    else:
        root = Path(__file__).resolve().parents[2]
        check_smu_limits()
        check_clients(root)
        env = dict(
            os.environ,
            LLAMA_SERVER=str(Path(__file__).resolve()),
            MODE="ar",
            QUANT="q4",
            TEST_RUN="1",
            WAVE_MAX="16",
            KLD_VERSION="v1",
        )
        proc = subprocess.run(
            ["scripts/llama.cpp/benchmark.sh"],
            check=False,
            env=env,
            cwd=root,
            stdout=subprocess.PIPE,
            text=True,
        )
        print(proc.stdout)
        proc.check_returncode()
        dest = Path(proc.stdout.splitlines()[0])
        raw = [
            json.loads(line)
            for line in (dest / "speed/speed.jsonl").read_text().splitlines()
        ]
        assert [r["repeat"] for r in raw] == [1] * 6 + [2] * 6 + [3] * 6
        assert len((dest / "speed/warmup.jsonl").read_text().splitlines()) == 3
        assert all(
            r["decode_tps"] == 127 / r["decode_wall"]
            and r["prefill_tps"] == 42 / r["ttft"]
            for r in raw
        )
        summary = json.loads((dest / "speed/summary.json").read_text())
        assert len(summary) == 6
        for row in summary:
            assert row["runs"] == 3 and row["timing"] == "client" and row["cached"] == 0
            for key in ("prefill_tps", "decode_tps"):
                lo, mid, hi = sorted(r[key] for r in raw if r["case"] == row["case"])
                assert row[key] == mid and row[key + "_range"] == [lo, hi]
        telemetry = json.loads((dest / "run.json").read_text())["telemetry"]
        assert "start" in telemetry and "end" in telemetry
        assert (
            telemetry["samples"]
            == len((dest / "telemetry.jsonl").read_text().splitlines())
            >= 2
        )
        changes = subprocess.check_output(
            ["scripts/llama.cpp/benchmark.sh", "--compare-speed", dest, dest],
            cwd=root,
            text=True,
        )
        assert len(changes.splitlines()) == 6
        assert all(
            json.loads(line)["decode_tps"] == {"change_pct": 0, "ranges_overlap": True}
            for line in changes.splitlines()
        )
        scores = [
            json.loads(line)
            for line in (dest / "waves/scores.jsonl").read_text().splitlines()
        ]
        assert [s["cached_tokens"] for s in scores] == [24, 24, 24, 48]
        assert [s["cached_requests"] for s in scores] == [8, 8, 8, 16]
        assert all(s["cache_unreported"] == 0 for s in scores)
        screen = subprocess.check_output(
            ["scripts/llama.cpp/benchmark.sh", "speed", "--short"],
            cwd=root,
            env=env,
            text=True,
        )
        folder = Path(screen.splitlines()[0])
        protocol = json.loads((folder / "run.json").read_text())["speed_protocol"]
        assert protocol["short"] and protocol["repeats"] == 1
        cases = json.loads((folder / "speed/summary.json").read_text())
        assert [row["case"] for row in cases] == ["prose_4k", "code_4k"]
        assert all(row["runs"] == 1 for row in cases)
        incomplete = subprocess.run(
            ["scripts/llama.cpp/benchmark.sh", "speed", "--short"],
            cwd=root,
            env=dict(env, TEST_RUN="incomplete"),
            check=False,
            capture_output=True,
            text=True,
        )
        assert (
            incomplete.returncode == 1
            and "incomplete screening decode" in incomplete.stderr
        )
        failed = Path(incomplete.stdout.splitlines()[0]) / "speed"
        assert (failed / "speed.jsonl").exists() and not (
            failed / "summary.json"
        ).exists()
        capped = subprocess.check_output(
            ["scripts/llama.cpp/benchmark.sh", "waves"],
            cwd=root,
            env=dict(env, WAVE_MAX="8"),
            text=True,
        )
        folder = Path(capped.splitlines()[0])
        assert (
            json.loads((folder / "run.json").read_text())["options"]["WAVE_MAX"] == "8"
        )
        assert [
            json.loads(line)["concurrency"]
            for line in (folder / "waves/scores.jsonl").read_text().splitlines()
        ] == [2, 4, 8]
        stats = json.loads((dest / "kld/scores.json").read_text())["symmetric_topk"]
        assert stats[-1]["positions"] == 1179
        cached = subprocess.run(
            ["scripts/llama.cpp/benchmark.sh", "speed"],
            check=False,
            env=dict(env, TEST_RUN="cached"),
            cwd=root,
            capture_output=True,
            text=True,
        )
        assert cached.returncode == 1 and "3 cached tokens" in cached.stderr
        failed = Path(cached.stdout.splitlines()[0]) / "speed"
        assert (failed / "speed.jsonl").exists()
        assert not (failed / "summary.json").exists()
        print(
            "Simulated launch, three warmed speed suites, eight waves, full collection and scoring passed."
        )
