"""Capture directly from one Nano backend under the shared benchmark lock."""

import json
import os
import subprocess as sp
import sys
from pathlib import Path

from loom import prepare
from score import DIGEST, digest, score, windows

CACHE = Path(".cache/nano-kld").resolve()
ROOT = Path(os.environ.get("MODELS", Path.home() / "models")).resolve() / "nemochonk"


CIRU = {
    "ciru-masterclass": (
        "1871aeaba29f937a071f6c3da84a461485258a14d55999c2583877eeed1929e6",
        "f61812646ce8a2edae7a78bb42ef4e3ad1ec7d1dfcd1cc06b4da0713bd1a6815",
    ),
    "ciru-crown": (
        "a0ae5abbaac2c6138377c3d473a7956117ad79d1cd5c801079b4feb9ec428428",
        "11a10fd3922b7d58017db27dcfd9582e22b3c4dab0a4aa585be172b5e7c9b24a",
    ),
}


def inputs():
    lines = []
    for r in windows():
        ids, positions = r["ids"], r["positions"]
        fields = [r["w"], len(ids), len(positions), *ids, *positions]
        lines.append(" ".join(map(str, fields)))
    return "\n".join(lines) + "\n"


def pack(profile):
    if profile == "crucible":
        return ROOT / "source"
    if profile == "libosmos":
        return ROOT / "libosmos/nemochonk-nano"
    if profile == "gufo":
        return next(
            (ROOT / "loom-q4/parameter/UD-Q4_K_XL").glob("*00001-of-00002.gguf")
        )
    raise ValueError(profile)


def weights(profile):
    if profile == "gufo":
        return weights("loom-q4")
    if profile in ("libosmos", "crucible"):
        expected = json.loads(Path(__file__).with_name("packs.json").read_text())[
            profile
        ]
        if any(digest(pack(profile) / name) != sha for name, sha in expected.items()):
            raise ValueError("unexpected weight checksum")
        return expected
    src = ROOT / profile
    if profile in CIRU:
        lock = src / "model.json.lock"
        if (digest(src / "model.json"), digest(lock)) != CIRU[profile]:
            raise ValueError("unexpected Ciru manifest")
        hashes = {}
        for item in json.loads(lock.read_text())["files"]:
            name = item["origin"]
            if digest(src / name) != item["sha256"]:
                raise ValueError(f"Ciru asset mismatch: {name}")
            if name.startswith("parameter/"):
                hashes[Path(name).name] = item["sha256"]
        return hashes
    if profile == "faf":
        if (
            digest(src / "tekken.json")
            != "27aeaa4a09f008272de4fb4636d39e11822ac0fe6b6c7431344a191d8f1bb70c"
        ):
            raise ValueError("wrong FAF tokenizer")
        actual = digest(src / "weights_near_native.faf")
        if actual != "a64ebc695b49a2d37a45ff201d07242a3a2eb77383abdb3e809f41dc44c44450":
            raise ValueError("wrong FAF pack")
        return {"weights_near_native.faf": actual}
    expected = {
        "loom-q4": "feb1c750e6153a5aa2554e1ece093484b85c6434aedea3d65bf62977019f9731",
        "loom-q8": "135aaab6d27dfe3fc1c9b135b7f1de7219959d610d2b2cd0b32166c10bc3e55a",
    }
    if (
        digest(src / "model.json") != expected[profile]
        or digest(src / "tokenizer.json")
        != "1c01b190d06dd4e57b15eb0fa46f0d4ae6b8c94f047cbb7529801880d126c1ce"
    ):
        raise ValueError("wrong Loom card or tokenizer")
    pattern = "UD-Q4_K_XL/*.gguf" if profile == "loom-q4" else "model*.safetensors"
    packs = {p.name: digest(p) for p in sorted((src / "parameter").glob(pattern))}
    if len(packs) != 2:
        raise ValueError("incomplete pack")
    if profile == "loom-q4":
        lock = json.loads((src / "model.json.lock").read_text())
        if packs != {
            Path(x["origin"]).name: x["sha256"]
            for x in lock["files"]
            if "/UD-Q4_K_XL/" in x["origin"]
        }:
            raise ValueError("Q4 hash mismatch")
    elif packs != {
        "model-experts.safetensors": "c27fc704868a9a4d27a41c86223156e79ef14085ff6b70221525c9eaf80d5201",
        "model.safetensors": "d1ac35c4c07a2fa5413baddd3dc763e0412f1439f81bbb1a99d75e747006d307",
    }:
        raise ValueError("Q8 hash mismatch")
    return packs


def capture(profile, out):
    src = ROOT / profile
    raw = out / "rows"
    if scratch := os.getenv("NANO_KLD_SCRATCH"):
        raw = Path(scratch).resolve() / profile / out.parent.name / "rows"
    raw.mkdir(parents=True)
    if profile in ("gufo", "crucible", "libosmos"):
        binary = profile
        if profile == "crucible" and os.getenv("VERSION") == "0.63.0":
            binary = "crucible-0630"
        cmd = [CACHE / binary, pack(profile), raw]
    elif profile == "faf":
        cmd = [CACHE / "faf", src / "weights_near_native.faf", raw, "2048", "1"]
    else:
        pkg = out / "package"
        prepare(src, pkg, ciru=profile in CIRU)
        cmd = [
            "scripts/loom/run.sh",
            CACHE / "loom",
            pkg,
            src / "parameter",
            raw,
            "chat-1m",
            "262144",
        ]
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
    from benchmark import gpu_clients_idle

    if not gpu_clients_idle():
        raise RuntimeError("GPU in use")
    with (out / "capture.log").open("x") as log:
        sp.run(cmd, check=True, text=True, input=inputs(), stdout=log, stderr=sp.STDOUT)
    return raw


def main(profile, out):
    ref = CACHE / "ref/teacher"
    manifest = Path("data/nemochonk/native-v2/manifest.json")
    meta = json.loads(manifest.read_text())
    if meta["fixture_sha256"] != DIGEST or len(meta["windows"]) != 20:
        raise ValueError("wrong reference")
    for w, expected in enumerate(meta["windows"]):
        if digest(ref / f"{w}.bin") != expected:
            raise ValueError(f"reference window {w} mismatch")
    hashes = weights(profile)
    raw = capture(profile, out)
    (out / "provenance.json").write_text(
        json.dumps(
            {
                "profile": profile,
                "weights": hashes,
                **(
                    {
                        "adapter": "Gufo 0.42.0 Loom embed",
                        "head": "native llm.logits",
                        "draft_depth": 0,
                    }
                    if profile in CIRU
                    else {}
                ),
                "manifest_sha256": digest(manifest),
                "windows": [digest(raw / f"{w}.bin") for w in range(20)],
            },
            indent=2,
        )
        + "\n"
    )
    score(ref, raw, out / "scores.json")


if __name__ == "__main__":
    if sys.argv[1:] == ["--inputs"]:
        print(inputs(), end="")
    else:
        main(sys.argv[1], Path(sys.argv[2]).resolve())
