#!/usr/bin/env python3
"""CPU-only integration test. Start a fake llama.cpp process via the real runner."""

import json
import os
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"data":[{"id":"test-only"}]}')

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200)
        self.end_headers()
        n = req["max_tokens"]
        usage = dict(
            prompt_tokens=42,
            completion_tokens=n,
            prompt_tokens_per_second=42,
            completion_tokens_per_second=10,
        )
        if req.get("stream"):
            for _ in range(2):
                event = {"choices": [{"text": "ok"}], "usage": usage}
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


if __name__ == "__main__":
    if "-m" in sys.argv:
        ThreadingHTTPServer.request_queue_size = 32
        ThreadingHTTPServer(("127.0.0.1", 18088), Handler).serve_forever()
    else:
        root = Path(__file__).resolve().parents[2]
        env = dict(
            os.environ,
            LLAMA_SERVER=str(Path(__file__).resolve()),
            MODE="ar",
            QUANT="q4",
            TEST_RUN="1",
        )
        proc = subprocess.run(
            ["scripts/llama.cpp/benchmark.sh"],
            env=env,
            cwd=root,
            stdout=subprocess.PIPE,
            text=True,
        )
        print(proc.stdout)
        proc.check_returncode()
        dest = Path(proc.stdout.splitlines()[0])
        assert len((dest / "speed/speed.jsonl").read_text().splitlines()) == 6
        assert len((dest / "waves/scores.jsonl").read_text().splitlines()) == 4
        stats = json.loads((dest / "kld/scores.json").read_text())["symmetric_topk"]
        assert stats[-1]["positions"] == 1179
        print(
            "Simulated launch, six prompts, eight waves, full collection and scoring passed."
        )
