"""Offline Qwen4 BF16 teacher. Run from repository root with a local pinned snapshot."""

import argparse
import json
import os
import platform
import subprocess
import tempfile
from pathlib import Path

import tokenizers
import torch
import transformers
from fixtures import TOKENIZER, V1, V2, inputs, sha
from score import capture_digest, read
from selected import project
from transformers import Qwen4MoeForConditionalGeneration

HERE = Path(__file__).resolve().parent


def verify_model(root, fp8=False):
    pin = json.loads(
        (HERE / ("fp8-checkpoint.json" if fp8 else "checkpoint.json")).read_text()
    )
    for name, digest in pin["files"].items():
        if sha(root / name) != digest:
            raise ValueError(f"checkpoint mismatch: {name}")
    return pin


@torch.inference_mode()
def forward(model, ids, positions, batch, chunk, *, memory_limit=None):
    """Select rows predicting positions. Replicate identical input to vary batch without padding."""
    cache = None
    stop = max(positions)
    step = chunk or stop
    for start in range(0, stop, step):
        end = min(start + step, stop)
        wanted = [p for p in positions if start < p <= end]
        x = torch.tensor([ids[start:end]] * batch, device=model.device)
        keep = (
            torch.tensor([p - 1 - start for p in wanted], device=x.device)
            if wanted
            else 1
        )
        out = model(input_ids=x, logits_to_keep=keep, use_cache=True, cache=cache)
        cache = out.cache
        if cache is None and end < stop:
            raise ValueError("chunk requires a cache")
        if wanted:
            if out.logits.shape[1] != len(wanted):
                raise ValueError("unexpected number of logits")
            for pos, row in zip(wanted, out.logits[0], strict=True):
                yield pos, row.float().log_softmax(-1)
        del out
        if memory_limit is not None:
            # KV growth changes allocation sizes on every step. Return stale
            # blocks to the shared host before they displace live CPU pages.
            reserved = torch.cuda.memory_reserved(x.device)
            if reserved > memory_limit * 0.9:
                torch.cuda.empty_cache()
            if end % 4096 == 0 or end == stop:
                print(
                    f"{end}/{stop} IDs, allocated={torch.cuda.memory_allocated(x.device)} reserved={torch.cuda.memory_reserved(x.device)}",
                    flush=True,
                )


def legacy_row(doc, lp, tok):
    dist = {}
    values, ids = lp.topk(200)
    for i, v in zip(ids.tolist(), values.tolist(), strict=True):
        dist.setdefault(tok.decode([i]), v)
    return {
        "w": doc["w"],
        "p": doc["p"],
        "off": doc["off"],
        "name": "transformers-bf16",
        "dist": dist,
    }


def map_ple(model, directory, device="cpu"):
    """Move the concatenated CPU PLE table to reclaimable file-backed pages."""
    name, weight = next(
        (k, w)
        for k, w in model.named_parameters()
        if k.endswith(".ngram_embedding.weight")
    )
    if (
        weight.device.type != "cpu"
        or weight.dtype != torch.bfloat16
        or not weight.is_contiguous()
    ):
        raise ValueError(f"{name}: expected contiguous BF16 CPU embedding")
    with tempfile.NamedTemporaryFile(dir=directory) as f, torch.no_grad():
        mapped = torch.from_file(
            f.name, shared=True, size=weight.numel(), dtype=weight.dtype
        ).view_as(weight)
        mapped.copy_(weight)
        if not torch.equal(mapped, weight):
            raise ValueError("mapped embedding mismatch")
        weight.set_(mapped)
    if torch.device(device).type != "cpu":
        # Qwen4 explicitly transfers n-gram indices and lookup outputs across devices.
        table = model.get_submodule(name.removesuffix(".weight"))
        table.weight = None
        try:
            model.to(device)
        finally:
            table.weight = weight


def cpu_model():
    path = Path("/proc/cpuinfo")
    if path.exists():
        for line in path.read_text().splitlines():
            if line.startswith("model name"):
                return line.partition(":")[2].strip()
    return platform.machine()


def capture(a, controls=False):
    fixture = V2 if a.v2 else V1
    if a.long:
        from long_context import build

        docs, digest = build()
    else:
        docs, digest = inputs(fixture), sha(fixture)
    teacher = read(a.teacher, docs, True, fixture=digest) if a.teacher else None
    tok = tokenizers.Tokenizer.from_file(str(TOKENIZER))
    if a.limit:
        docs = docs[: a.limit]
    pin = verify_model(a.model, a.fp8)
    a.out.mkdir(parents=True, exist_ok=False)
    device = torch.device(a.device)
    manifest = {
        "checkpoint": pin,
        "tokenizer": sha(TOKENIZER),
        "fixture": digest,
        "teacher": capture_digest(a.teacher) if a.teacher else None,
        "generator": sha(Path(__file__)),
        "commit": os.environ.get("KLD_COMMIT")
        or subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "torch": torch.__version__,
        "transformers": transformers.__version__,
        "tokenizers": tokenizers.__version__,
        "python": platform.python_version(),
        "rocm": torch.version.hip,
        "cuda": torch.version.cuda,
        "hardware": torch.cuda.get_device_name(device)
        if device.type == "cuda"
        else cpu_model(),
        "threads": torch.get_num_threads(),
        "settings": {
            k: v for k, v in vars(a).items() if k not in ("model", "out", "teacher")
        },
        "dtype": "bfloat16",
        "kv_dtype": "bfloat16",
        "log_softmax": "float32",
        "use_cache": True,
        "use_kernels": False,
        "image": os.environ.get("KLD_IMAGE"),
        "seed": 0,
        "status": "started",
    }

    if a.long and device.type == "cuda":
        total = torch.cuda.get_device_properties(device).total_memory
        limit = min(88 * 1024**3, int(0.9 * total))
        index = torch.cuda.current_device() if device.index is None else device.index
        torch.cuda.set_per_process_memory_fraction(limit / total, index)
        manifest["allocator_limit_bytes"] = limit

    (a.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    torch.manual_seed(0)
    if a.fp8:
        from fp8 import convert

        with tempfile.TemporaryDirectory(dir=a.out) as temp:
            manifest["reconstruction"] = convert(a.model, Path(temp))
            model, loading = load(Path(temp), a, device)
    else:
        model, loading = load(a.model, a, device)
    return finish(a, controls, model, loading, device, manifest, docs, teacher, tok)


def load(path, a, device):
    return Qwen4MoeForConditionalGeneration.from_pretrained(
        path,
        local_files_only=True,
        use_safetensors=True,
        use_kernels=False,
        dtype=torch.bfloat16,
        device_map="cpu" if a.mmap_ple else str(device),
        attn_implementation=a.attention,
        output_loading_info=True,
    )


def finish(a, controls, model, loading, device, manifest, docs, teacher, tok):
    if (
        loading["missing_keys"]
        or loading["mismatched_keys"]
        or loading.get("error_msgs")
    ):
        raise ValueError(f"incomplete model: {loading}")
    model.eval()
    if a.mmap_ple:
        map_ple(model, a.out, device)
    manifest.update(
        unused=sorted(loading["unexpected_keys"]),
        model_class=type(model).__name__,
        experts=model.config.text_config._experts_implementation,
        embedding_device=str(
            next(
                w.device
                for k, w in model.named_parameters()
                if k.endswith(".ngram_embedding.weight")
            )
        ),
        attention=model.config.text_config._attn_implementation,
        state_dtype=model.config.text_config.mamba_ssm_dtype,
    )
    write_rows(a.out, model, docs, teacher, tok, manifest)
    if controls:
        for label, change in [
            ("batch", {"batch": 2}),
            ("chunk", {"chunk": 128}),
            ("sdpa", {"attention": "sdpa"}),
        ]:
            out = a.out.parent / label
            out.mkdir(exist_ok=False)
            settings = manifest["settings"] | change
            if label == "sdpa":
                model.set_attn_implementation("sdpa")
            torch.manual_seed(0)
            control = manifest | {
                "settings": settings,
                "attention": model.config.text_config._attn_implementation,
                "resident_after_repeat": True,
            }
            write_rows(out, model, docs, teacher, tok, control)


def write_rows(out, model, docs, teacher, tok, metadata):
    manifest = metadata.copy()
    settings = manifest["settings"]

    def save():
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    save()
    raw = out / "raw.jsonl"
    count = 0
    with raw.open("x", buffering=1) as f:
        for doc in docs:
            positions = doc["positions"] if settings["v2"] else [len(doc["ids"])]
            for pos, lp in forward(
                model,
                doc["ids"],
                positions,
                settings["batch"],
                settings["chunk"],
                memory_limit=manifest.get("allocator_limit_bytes"),
            ):
                if settings["v2"]:
                    ref = teacher[doc["w"], pos] if teacher else None
                    row = project(doc, pos, lp, manifest["fixture"], ref)
                else:
                    row = legacy_row(doc, lp, tok)
                print(json.dumps(row, allow_nan=False), file=f)
                count += 1
    manifest.update(status="complete", positions=count, raw=sha(raw))
    save()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--device", choices=["cuda", "cpu"], default="cuda")
    p.add_argument("--attention", choices=["eager", "sdpa"], default="eager")
    p.add_argument("--batch", type=int, default=1)
    p.add_argument("--chunk", type=int, default=0)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument(
        "--v2", action="store_true", help="teacher-force the token-first windows"
    )
    p.add_argument(
        "--teacher",
        type=Path,
        help="select IDs from a complete v2 teacher for controls",
    )
    p.add_argument(
        "--mmap-ple",
        action="store_true",
        help="back the CPU n-gram table with a temporary file",
    )
    p.add_argument(
        "--controls",
        action="store_true",
        help="follow a repeat with resident batch, chunk and SDPA controls",
    )
    p.add_argument(
        "--fp8", action="store_true", help="run the official FP8 weight control in BF16"
    )
    p.add_argument(
        "--long", action="store_true", help="paired 4K, 32K and 128K contexts"
    )
    a = p.parse_args()
    if a.long:
        if a.v2 or a.controls or a.limit or not a.chunk:
            p.error("--long requires --chunk and a complete separate run")
        a.v2 = True
    if a.fp8 and not (a.v2 and a.teacher):
        p.error("--fp8 requires --v2 and --teacher")
    controls = vars(a).pop("controls")
    if controls and (
        a.batch != 1
        or a.chunk
        or a.attention != "eager"
        or a.out.name != "repeat"
        or (a.v2 and not a.teacher)
    ):
        p.error(
            "--controls requires a default repeat directory named repeat and a teacher for v2"
        )
    if a.teacher and not a.v2:
        p.error("--teacher requires --v2")
    if a.batch < 1 or min(a.chunk, a.limit) < 0:
        p.error("expected positive batch and nonnegative chunk/limit")
    capture(a, controls)
