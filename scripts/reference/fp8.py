"""Reconstruct the pinned Qwen FP8 weights for the same BF16 execution as the teacher."""

import json
from contextlib import ExitStack
from pathlib import Path

import torch
from fixtures import sha
from safetensors import safe_open
from safetensors.torch import save_file
from transformers.integrations.finegrained_fp8 import Fp8Dequantize


def convert(root, out):
    """Stream one shard at a time. Keep PLE shards and fuse experts as in Qwen BF16."""
    config = json.loads((root / "config.json").read_text())
    quant = config.pop("quantization_config")
    if quant["quant_method"] != "fp8" or quant["weight_block_size"] != [128, 128]:
        raise ValueError("unexpected FP8 layout")
    index = json.loads((root / "model.safetensors.index.json").read_text())[
        "weight_map"
    ]
    converter = Fp8Dequantize(None)
    target = {}
    files = {}

    def save(weights):
        name = f"weights-{len(files):04d}.safetensors"
        if target.keys() & weights.keys():
            raise ValueError("duplicate output tensors")
        save_file(weights, out / name, metadata={"format": "pt"})
        files[name] = sha(out / name)
        target.update(dict.fromkeys(weights, name))

    with ExitStack() as stack:
        shards = {
            name: stack.enter_context(safe_open(root / name, framework="pt"))
            for name in sorted(set(index.values()))
        }
        remaining = set(index)

        def get(name):
            remaining.remove(name)
            return shards[index[name]].get_tensor(name)

        scale_name = next(
            n for n in index if n.endswith(".ngram_embedding.weight_scale")
        )
        ple_scale = get(scale_name)
        layers = sorted({n.split(".experts.")[0] for n in index if ".experts." in n})
        if len(layers) != 41 or ple_scale.numel() != 1:
            raise ValueError("unexpected expert or PLE layout")
        for layer in layers:

            def expert(i, proj, layer=layer):
                name = f"{layer}.experts.{i}.{proj}_proj.weight"
                weight = get(name)
                scale = get(name + "_scale_inv")
                if (
                    weight.dtype != torch.float8_e4m3fn
                    or tuple(s * 128 for s in scale.shape) != weight.shape
                ):
                    raise ValueError(name)
                return converter._dequantize_one(weight, scale, torch.bfloat16)

            for proj in ("down", "gate_up"):
                weight = torch.stack(
                    [
                        torch.cat([expert(i, p) for p in proj.split("_")], dim=0)
                        for i in range(256)
                    ]
                )
                save({f"{layer}.experts.{proj}_proj": weight})
                del weight
        for shard in shards:
            weights = {}
            for name in sorted(n for n in remaining if index[n] == shard):
                weight = get(name)
                if ".ngram_embedding.shard_" in name:
                    if weight.dtype != torch.float8_e4m3fn:
                        raise ValueError(name)
                    weight = weight.bfloat16() * ple_scale
                if weight.dtype == torch.float8_e4m3fn or "weight_scale" in name:
                    raise ValueError(f"unhandled FP8 tensor {name}")
                weights[name] = weight
            if weights:
                save(weights)
    if remaining or len(target) != 1466:
        raise ValueError("incomplete conversion")
    (out / "config.json").write_text(json.dumps(config))
    (out / "model.safetensors.index.json").write_text(
        json.dumps({"metadata": {}, "weight_map": target})
    )
    return {
        "script": sha(Path(__file__)),
        "weights": files,
        "execution": "FP8 weights reconstructed in BF16, no activation quantization",
    }
