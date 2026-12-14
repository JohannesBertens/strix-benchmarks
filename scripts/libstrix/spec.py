"""Run upstream v0.3.4 spec_speed passes on our already-warm Podman endpoint."""

import hashlib
import json
import sys
import tempfile
import urllib.request
from pathlib import Path

REVISION = "b74f33b5e105ebe91f0a8e5baffc63b29ebb1667"


HASHES = {
    "common": "47a916ba18929e3f02de345792f9fbebfd4257fe3df16492b1840147705aa4d4",
    "spec_equiv": "ef8d154fd954ecc468983cbb0d99883ee966bbaf48c91b3402d31a9cd367b891",
    "spec_speed": "4ed709569928f8063c9b9f67d9f88b2782ad8657e3184decdf62787c76b23c22",
}


def main():
    with tempfile.TemporaryDirectory() as work:
        for module in ("common", "spec_equiv", "spec_speed"):
            url = f"https://raw.githubusercontent.com/asf0/libstrix/{REVISION}/bench/container/{module}.py"
            with urllib.request.urlopen(url, timeout=60) as response:
                source = response.read()
            if hashlib.sha256(source).hexdigest() != HASHES[module]:
                raise RuntimeError(f"Unexpected {module} source")
            Path(work, module + ".py").write_bytes(source)
        sys.path.insert(0, work)
        from spec_speed import PROMPTS, Server, one_pass

        # Use only the HTTP client. Podman lifecycle belongs to the shell runner.
        server = Server("")
        server.model = server.get("/v1/models")["data"][0]["id"]
        for prompt in PROMPTS[:2]:
            if "error" in (response := server.chat(prompt, max_tokens=32)):
                raise RuntimeError(response["error"])
        for n in (1, 4, 8, 16):
            print(json.dumps(one_pass(server, PROMPTS, n, 256, False)), flush=True)


if __name__ == "__main__":
    main()
