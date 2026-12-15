# Quality reference

## Historical v1 capture, 11 December 2026

The [capture notes](https://github.com/JohannesBertens/llama-strix/blob/47c8adf6c876ac6506d87c7be89b8fd015b32425/results.md#december-11-canonical-bf16-kld-reference-and-noise-floor-on-big-ai)
identify llama.cpp b13193 (64812a72bed8cc8b4c7430771c0d69cac7f813ad),
Release CUDA sm_120, FlashAttention enabled, one NVIDIA RTX PRO 6000
Blackwell 96 GB. Both archived JSONLs under logs/kld-bf16-20261211
match the SHA-256 digests in [the input manifest](../../data/SHA256SUMS).

The model was [unsloth/Qwen4-35B-A3B-GGUF](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/3260a77d6f04ad2a5b227b1915b6a1d148140fad),
BF16, with the PLE table on CPU (`-ot per_layer_token_embd=CPU`).
SHA-256 in BF16 shard order follows.

```text
395c2816afa6350a6ad980d892c562912962d59c3057bde68c186536ead23bf1
abb6e4ca93dbed61788cddb2d27e2c9d1f8b75997a86637c54a234b05d79bbb4
44bd68cdb9d018921156a0f8616163ca89876c37f61152f8ecb88f6496d11dc9
```

The client sent 1,180 bare prefix ID arrays to llama-server
`/v1/completions`, with prompt caching disabled, one completion token
and 200 log probabilities requested. The canonical run used `-b 2048 -ub 512`.
The repeat changed `-ub` to 128. The complete server command and KV dtype
are unconfirmed. The separately documented llama-perplexity experiment
used different inputs and cannot supply missing server flags.

Index 453 has too few distinct decoded strings, leaving 1,179 comparisons.
The v1 scorer truncates both lists to 20, sums in the teacher-to-student
direction, substitutes the student's last retained log probability for
missing entries and omits the tail. Historical “floor” fields measure
configuration sensitivity. They cannot establish identical-run variability
or isolate weight precision from shared implementation effects.

Run `.venv/bin/python scripts/reference/audit.py` from the repository root.
It compares the same 1,179 keys on the December 14 AR captures, splitting each
by whether the original prefix IDs survive encoding the entire window.
895 change (repeat mean 0.04930), 284 survive (0.00952). A word continuation
can occur in either group. This association alone does not establish cause.

The paired FP8 minus Q4 difference uses the 20 source windows as bootstrap
units. Inspect the Q8 and INT4 controls, checkpoint lineage, KV precision
and kernel settings before attributing an inversion to weights or teacher.
The diagnostic never selects a teacher based on engine ordering.
