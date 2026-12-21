"""Replay the libosmos plan via the image's native streaming token client."""

import asyncio
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def replay(out, cid):
    src = Path(os.getenv("OSMOS_SRC", ".cache/libosmos-0343")) / "tools/serve"
    digest = hashlib.sha256((src / "agent_bench.py").read_bytes()).hexdigest()
    if digest != "54d42104c7f813ef6feef92601cdc00f13a079e1036d4259838b556660be6c37":
        raise ValueError("expected the pinned libosmos 0.34.3 agent_bench.py")
    sys.path.insert(0, str(src.resolve()))
    import agent_bench

    plan = agent_bench.workload(1, 4, 8)
    text = agent_bench.Text(
        agent_bench.read_ids("data/speed/prose_32k.ids")[:16384]
        + agent_bench.read_ids("data/speed/code_32k.ids")[:8192]
    )
    for i, lane in enumerate(plan):
        for k, turn in enumerate(lane):
            turn["ids"] = text.take(f"{i}.{k}", turn["new"])
    result = subprocess.run(
        [
            "podman",
            "exec",
            "-i",
            "-w",
            "/halogen/tools",
            cid,
            "python3",
            "-c",
            Path(__file__).read_text(),
            os.environ["MODE"],
        ],
        input=json.dumps(plan),
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        timeout=1800,
    )
    data = json.loads(result.stdout.splitlines()[-1])
    for turn in data["res"]["turns"]:
        turn["hash"] = f"{agent_bench.hash_tokens(turn.pop('ids')):016x}"
    data["hashes"] = {
        f"{t['agent']}.{t['turn']}": t["hash"] for t in data["res"]["turns"]
    }
    streams = data.pop("streams")
    if len(data["hashes"]) != 32 or len(streams) != 32:
        raise ValueError("expected 32 turns")
    origin = min(a for a, _ in streams.values())
    streams = {key: [a - origin, b - origin] for key, (a, b) in streams.items()}
    for name, obj in (("streams", streams), ("turns", data)):
        (out / f"{name}.json").write_text(json.dumps(obj, indent=2) + "\n")


async def native(plan):
    from serve_api import Engine

    engine = Engine("127.0.0.1", 8730)
    for _ in range(600):
        try:
            await engine.connect()
            break
        except ConnectionRefusedError:
            await asyncio.sleep(1)
    else:
        raise TimeoutError("engine startup")
    print(engine.info, file=sys.stderr, flush=True)
    # agent_bench passes no --eos. libosmos tools/serve/cli.c defaults to ID 1.
    eos = [1]
    drafter = 0 if sys.argv[1] == "ar" else None
    turns, streams = [], {}
    clock = time.monotonic

    async def agent(i, lane):
        history = []
        for k, step in enumerate(lane):
            prompt = history + step["ids"]
            if len(prompt) + step["max_new"] > 65536:
                raise ValueError("context exceeded")
            ids = []
            start = origin if not k else clock()
            done = None
            async for token, status, _ in engine.generate(
                prompt, step["max_new"], eos, drafter=drafter
            ):
                if token is not None:
                    last = clock()
                    if not ids:
                        first = last
                    ids.append(token)
                if status is not None:
                    done = status
            print(i, k, len(ids), done, file=sys.stderr, flush=True)
            if (
                not ids
                or not done
                or (drafter == 0 and done["drafter"] != 0)
                or done["reason"] not in ("length", "stop", "eos", "max")
            ):
                raise RuntimeError("incomplete turn")
            streams[f"{i}.{k}"] = [first, last]
            turns.append(
                {
                    "agent": i,
                    "turn": k,
                    "new": step["new"],
                    "reused": done["n_cached"],
                    "first": first - start,
                    "done": last - start,
                    "tokens": len(ids),
                    "ids": ids,
                }
            )
            history = prompt + ids
            if k + 1 < len(lane):
                await asyncio.sleep(step["tool_s"])
        return clock() - origin

    origin = clock()
    walls = await asyncio.gather(*(agent(i, lane) for i, lane in enumerate(plan)))
    res = {
        "label": "halogen",
        "eos": eos,
        "turns": turns,
        "errors": [],
        "wall": clock() - origin,
        "agents": walls,
    }
    print(json.dumps({"res": res, "streams": streams}))
    await engine.close()


if __name__ == "__main__":
    if sys.argv[0] == "-c":
        asyncio.run(native(json.load(sys.stdin)))
    else:
        replay(Path(sys.argv[1]), sys.argv[2])
