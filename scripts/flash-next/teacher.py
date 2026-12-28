"""Stream the pinned BF16 Flash Next checkpoint through Transformers one layer at a time."""

import argparse
import json
from pathlib import Path
import sys
import torch
from safetensors import safe_open
from tokenizers import Tokenizer
import transformers
from transformers.models.qwen4_exp.modeling_qwen4_exp import (
    Qwen4ExpTextModel,
    Qwen4ExpTextRotaryEmbedding,
)
from reference_weights import REVISION

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reference"))
from fixtures import inputs, sha, V1, V2
from selected import project
from score import read


def check_tokens(root):
    tok = Tokenizer.from_file(str(root / "tokenizer.json"))
    docs = inputs(V2)
    texts = {r["w"]: r["prompt"] + r["actual"] for r in inputs(V1)}
    for d in docs:
        if tok.encode(texts[d["w"]], add_special_tokens=False).ids != d["ids"]:
            raise ValueError(f"Different tokenizer in window {d['w']}")
    return docs


@torch.inference_mode()
def capture(root, out, plan):
    docs = check_tokens(root)
    config = transformers.AutoConfig.from_pretrained(
        root, local_files_only=True
    ).text_config
    config._attn_implementation = "eager"
    config._experts_implementation = "eager"
    index = json.loads((root / "model.safetensors.index.json").read_text())[
        "weight_map"
    ]
    with torch.device("meta"):
        model = Qwen4ExpTextModel(config).eval()
    model.rotary_emb = Qwen4ExpTextRotaryEmbedding(config)
    prefix = "model.language_model."
    suffix = "ngram_embedding.weight"
    names = {prefix + k for k in model.state_dict()}
    (ple,) = [name for name in names if name.endswith(suffix)]
    shards = [
        ple.removesuffix("weight") + f"shard_{i}.weight"
        for i in range(config.split_ngram_parts)
    ]
    expected = names.difference([ple]).union(shards)
    actual = {k for k in index if k.startswith(prefix)}
    if expected != actual:
        raise ValueError(sorted(expected ^ actual)[:8])
    print(
        "Validated",
        len(docs),
        "windows and",
        len(actual),
        "checkpoint entries",
        flush=True,
    )
    if plan:
        return
    out.mkdir(parents=True, exist_ok=False)
    raw = out / "raw.jsonl"
    fixture = sha(V2)
    meta = dict(
        revision=REVISION,
        transformers=transformers.__version__,
        torch=str(torch.__version__),
        fixture=fixture,
        dtype="bfloat16",
        device=torch.cuda.get_device_name(),
        attention="eager",
        experts="eager",
        status="started",
        use_cache=False,
        batch=len(docs),
    )

    def save():
        (out / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")

    save()

    def tensor(name):
        with safe_open(root / index[name], framework="pt", device="cpu") as src:
            return src.get_tensor(name)

    def transfer(name):
        t = tensor(name)
        return t.to("cuda", dtype=torch.bfloat16 if t.is_floating_point() else t.dtype)

    def load(module, base):
        state = {}
        for k, orig in module.state_dict().items():
            name = prefix + base + "." + k
            if name == ple:
                # Match Transformers' dim-0 concatenation without materializing the full table.
                embedding = module.get_submodule(k.removesuffix(".weight"))
                tables = [tensor(s) for s in shards]
                if (sum(t.shape[0] for t in tables), tables[0].shape[1]) != tuple(
                    orig.shape
                ):
                    raise ValueError("Invalid ngram table")

                def lookup(ids):
                    cpu = ids.cpu()
                    result = torch.empty(
                        (*cpu.shape, tables[0].shape[-1]), dtype=torch.bfloat16
                    )
                    start = 0
                    for t in tables:
                        end = start + len(t)
                        mask = (cpu >= start) & (cpu < end)
                        result[mask] = t[(cpu[mask] - start)].to(torch.bfloat16)
                        start = end
                    if cpu.min() < 0 or cpu.max() >= start:
                        raise ValueError("Bad ngram ID")
                    return result.to(ids.device)

                embedding.forward = lookup
                state[k] = orig
            else:
                state[k] = transfer(name)
        module.load_state_dict(state, assign=True, strict=True)

    def enter(layer, args):
        print("Loading", layer.label, flush=True)
        load(layer, layer.label)

    def leave(layer, args, output):
        layer.to_empty(device="meta")

    model.rotary_emb.to("cuda")
    for name, module in model.named_children():
        if name == "layers":
            for i, layer in enumerate(module):
                layer.label = f"layers.{i}"
                layer.register_forward_pre_hook(enter)
                layer.register_forward_hook(leave)
        elif name != "rotary_emb":
            load(module, name)
    ids = torch.nn.utils.rnn.pad_sequence(
        [torch.tensor(d["ids"][:-1]) for d in docs], batch_first=True, padding_value=0
    ).cuda()
    # Right padding is outside every causal prefix used for scoring.
    hidden = model(input_ids=ids, use_cache=False).last_hidden_state
    head = transfer("lm_head.weight")
    with raw.open("x") as stream:
        for i, d in enumerate(docs):
            pos = d["positions"]
            x = hidden[i, torch.tensor(pos, device="cuda") - 1]
            logits = torch.nn.functional.linear(x, head).float().log_softmax(-1).cpu()
            for p, lp in zip(pos, logits, strict=True):
                print(
                    json.dumps(project(d, p, lp, fixture), allow_nan=False), file=stream
                )
            print("Saved window", d["w"], flush=True)
    meta.update(positions=len(read(raw, docs, True)), raw=sha(raw), status="complete")
    save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--plan", action="store_true")
    capture(**vars(parser.parse_args()))
