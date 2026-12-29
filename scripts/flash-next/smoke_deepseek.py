"""Exercise the DeepSeek wave client and verifier on a temporary loopback endpoint. No GPU or saved results."""

import threading, tempfile, subprocess, sys, json, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from load_report import (
    validate,
    hashes,
    SIZES,
    ds_settings,
    ds_tokenizer,
    chat_settings,
    CHAT_FAMILIES,
)


class Client(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["content-length"])))
        assert ("messages" in q) == (self.path == "/v1/chat/completions")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for c in ["a", "b"]:
            data = dict(
                choices=[dict(text=c)],
                usage=dict(
                    prompt_tokens=32768 if q["max_tokens"] == 2048 else 3182,
                    completion_tokens=q["max_tokens"],
                    prompt_tokens_details=dict(cached_tokens=0),
                ),
            )
            self.wfile.write(("data: " + json.dumps(data) + "\n\n").encode())
            self.wfile.flush()
            time.sleep(0.005)
        self.wfile.write(b"data: [DONE]\n\n")


def main():
    ThreadingHTTPServer.request_queue_size = 64
    server = ThreadingHTTPServer(("127.0.0.1", 0), Client)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for name, w in [
        ("htr-155", "control"),
        ("ds-loom", "chat"),
        ("ds-loom", "32k"),
        ("htr-155", "short"),
        *(
            (profile, workload)
            for profile in CHAT_FAMILIES
            for workload in ("chat", "short")
        ),
    ]:
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            settings = (
                chat_settings(name) if name in CHAT_FAMILIES else ds_settings(name, w)
            )
            (p / "run.json").write_text(
                json.dumps(
                    dict(
                        **settings,
                        engine=name,
                        workload=w,
                        phases=dict(waves="complete"),
                    )
                )
            )
            (p / "waves").mkdir()
            path = p / "waves/waves.jsonl"
            subprocess.run(
                [
                    sys.executable,
                    "scripts/common/run.py",
                    "--engine",
                    name,
                    "--mode",
                    settings["mode"],
                    "--base",
                    f"http://127.0.0.1:{server.server_port}",
                    "--api",
                    settings["api"],
                    "--wave-tokenizer",
                    ds_tokenizer(),
                    "--model",
                    settings["model"],
                    "--waves",
                    "ABCDEFGH" if w == "short" else "ABCDEFG",
                    "--out",
                    path,
                    "--extra-json",
                    json.dumps(settings["options"]),
                    *(["--continuation", w] if w in SIZES else []),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            with (p / "waves/scores.jsonl").open("w") as f:
                subprocess.run(
                    [sys.executable, "scripts/common/scores.py", path],
                    stdout=f,
                    check=True,
                )
            print(
                name,
                w,
                len(
                    validate(
                        p,
                        {"profile": name},
                        w,
                        hashes(w, ds_tokenizer(), added_tokens=int(name == "htr-155"))
                        if w in SIZES
                        else None,
                    )
                ),
                "levels verified",
            )
    server.shutdown()


if __name__ == "__main__":
    main()
