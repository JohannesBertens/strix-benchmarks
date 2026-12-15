# Quality reference

The opt-in [v2 teacher](../../data/bf16-v2/teacher.jsonl.gz) is a gzip copy of the complete Transformers capture. Its [manifest](../../data/bf16-v2/manifest.json) records the model revision, shard hashes, generator commit, runtime and uncompressed SHA-256. Use `data/bf16-v2/teacher.jsonl.gz` directly as the teacher argument to score.py or native.py. The regular engine launchers retain v1.

## How stable is v2?

The December 15 Strix Halo capture used batch one, an unchunked forward
pass and eager attention. The fresh-process repeat reproduced every byte
of the teacher JSONL. Its SHA-256 is recorded in the teacher manifest.
The [control runner](https://github.com/JohannesBertens/strix-benchmarks/commit/83aeffe82ae0002dc370ef4a8628fb0800767a09)
then reused the weights, changing one setting per run. All comparisons
cover 10,240 positions across the same 20 windows.

| BF16 control | Mean KL in nats | Top-1 agreement | Flips among 4,415 confident predictions |
|---|---:|---:|---:|
| Identical repeat | 0.00000 | 100.00% | 0 |
| Batch two | 0.02109 | 94.24% | 3 |
| Prefill chunks of 128 IDs | 0.02157 | 94.09% | 4 |
| SDPA attention | 0.01950 | 94.18% | 3 |

All three changed configurations miss the provisional 0.005 KL and 98%
agreement targets. Treat v2 as experimental. Preserve the reference settings
when comparing releases. Window bootstrap intervals measure sampling
variation and leave implementation sensitivity unaccounted for. For close
rankings, repeat the comparison with an alternative teacher, gathering the
student probabilities again on that teacher's chosen IDs. Subtracting a
constant from KL cannot correct this sensitivity.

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

## Transformers bridge on historical IDs

Use Python 3.12 in a separate environment with the appropriate torch build
and `pip install -r scripts/reference/requirements.txt`. The pinned
[Qwen snapshot](https://huggingface.co/Qwen/Qwen4-35B-A3B/tree/c93e56b88723044caa5fb44d752795e41f7a0cc8)
needs approximately 114 GB on disk and sufficient device memory for all
weights plus activations. Its tokenizer-compat/tokenizer.json matches
data/tokenizer.json. The generator verifies all 33 shards, the index,
configuration and fixed inputs. It uses the installed Qwen4 implementation
without remote code, no chat template, inference mode, BF16 and FP32 log-softmax.

On a reserved, idle accelerator, set MODEL to the local snapshot directory.
Use a fresh output directory for each capture. Run from repository root.

```bash
ref=scripts/reference
base=results/reference/$(date -u +%Y%m%dT%H%M%SZ)
python "$ref/generate.py" "$MODEL" "$base/canonical"
python "$ref/generate.py" "$MODEL" "$base/repeat"
python "$ref/generate.py" "$MODEL" "$base/batch" --batch 2
python "$ref/generate.py" "$MODEL" "$base/chunk" --chunk 128
python "$ref/generate.py" "$MODEL" "$base/sdpa" --attention sdpa
python "$ref/audit.py" --teacher "$base/canonical/raw.jsonl" --repeat "$base/repeat/raw.jsonl"
```

Batch controls replicate each input and score the first lane. Each document
starts with fresh cache state. Use `--limit 8` for preflight only. The
canonical and identical repeat need separate processes. Check backend support
before interpreting SDPA. Output stays separate from v1 and incomplete runs
retain a started manifest and any captured rows.

Run `python "$ref/validate.py" "$base"` for the matched v1 repeat matrix.
Provisional review thresholds are mean divergence ≤0.0001 and agreement ≥99.9%
for the identical repeat, ≤0.005 and ≥98% for changed execution settings.
Investigate misses. The historical llama.cpp BF16 control includes conversion
and hardware differences. Its comparison has no pass threshold.

## Token-first v2 fixture

`data/quality-v2.jsonl` has 20 original windows. Each row stores the full
token array and 512 distinct zero-based target positions spaced uniformly
by integer division from 256 through the final ID. This retains at least
256 context tokens, spans every window and weights windows equally.
At position p, feed ids[:p] and score ids[p]. A causal forward pass uses
logit row p−1. Never append generated text or tokenize a suffix separately.

```bash
.venv/bin/python scripts/reference/fixtures.py | cmp - data/quality-v2.jsonl
```

## Selected-ID scoring

`python scripts/reference/score.py teacher/raw.jsonl repeat=repeat/raw.jsonl q4=q4/raw.jsonl fp8=fp8/raw.jsonl`

Each JSONL record contains the fixture SHA-256, w, position, target, target_lp,
full-vocabulary top1 ID, 200 teacher IDs in descending teacher probability
order and lp (201 natural log probabilities). Entry 201 is the probability
of all other IDs combined, computed from the full distribution. Target and
argmax are separate diagnostics. A student's own top 200 cannot substitute
for the selected IDs. Engines with only top-k HTTP output remain v1 only.

Scores use KL(teacher || student) on this partition. It loses distinctions
within the tail. The scorer removes only floating-point normalization drift,
rejects missing positions, and bootstraps 20 windows with replacement 10,000
times with seed 0. Pair differences use the same windows. NLL uses the true
held-out token even if outside the selected IDs. A flip is counted when the
teacher's top-two log probability gap is at least two nats.

## Teacher-forced Transformers capture

```bash
python "$ref/generate.py" "$MODEL" "$base/v2" --v2
teacher="$base/v2/raw.jsonl"
python "$ref/generate.py" "$MODEL" "$base/v2-repeat" --v2 --teacher "$teacher"
python "$ref/score.py" "$teacher" repeat="$base/v2-repeat/raw.jsonl"
```

Repeat the batch, chunk and attention controls with `--v2 --teacher "$teacher"`.
The same causal pass scores all selected positions of a window. Only the
canonical teacher selects its own top IDs. Controls project onto those IDs.
The tail is reduced directly in log space to retain tiny residual masses.

## Native v2 capture

On an idle, reserved host with the Halogen prerequisites from the root README,
use `python "$ref/native.py" "$teacher" "$base/halogen" --halogen --chunk 1024`.
This reuses the pinned Halogen ppl driver, one pass per full window, retaining
local binary rows under work/. It acquires the benchmark lock and checks
port 18088. Check GPU availability separately. Inspect the work log on failure.

For an external causal logits exporter, use `--dumps DIR` instead of
`--halogen`. Supply window-W.ids.json (exact JSON array consumed by the
engine) and window-W.bin (little-endian float32, no header, one row of
248320 logits per input ID except the final one). Row zero predicts the
second ID. Preserve the engine version and launch settings with the dumps.
Use the separate reference environment for projection. Only publish scores
after checking the exporter against single-prefix controls.

Run `python scripts/reference/test_quality.py` in the reference environment
for the small random Qwen4 CPU alignment test, native dump indexing, partition
arithmetic and coverage rejection tests. These tests produce no benchmark data.

For CPU runs on memory-constrained Linux hosts add `--device cpu --mmap-ple`.
This copies the already assembled BF16 n-gram embedding into a temporary
file in the output directory, checks exact equality, and keeps the mapping
after unlinking it. Allow another 41 GB of local disk during capture. The
kernel can reclaim unused pages. Set a memory limit appropriate to the
host and keep the thread count constant across controls.

For a GPU with sufficient space for the compute weights only, combine
`--device cuda --mmap-ple` (also applies to ROCm). Transformers loads on
CPU first, then moves everything except the mapped lookup table to the
accelerator. Qwen's own embedding implementation transfers lookup IDs and
outputs. External Hub kernels are disabled. The CPU requirements pin torch
2.15.0. The gfx1151 environment uses the torch 2.14.0+rocm10.1.0 build from
`ghcr.io/asf0/strix-vllm:0.3.4` with the same Transformers, tokenizers and
accelerate pins. For an isolated container without .git, set KLD_COMMIT to
the mounted checkout's commit and KLD_IMAGE to the container digest. Compare
controls within one runtime. The CPU and GPU environments differ.

### Reproduce the Strix Halo environment

Install uv and Python 3.14, prepare the root .venv, pull the libstrix 0.3.4
image, and reserve the GPU. The wrapper checks its digest, takes the lock,
checks port 18088, and installs the pinned Python overlay outside the image.
The model directory is mounted read-only. The Python process inside the
container has no network access.

```bash
export MODEL="$HOME/models/Qwen/Qwen4-35B-A3B-c93e56b8"
.venv/bin/hf download Qwen/Qwen4-35B-A3B \
  --revision c93e56b88723044caa5fb44d752795e41f7a0cc8 \
  --include 'model-*.safetensors' --include 'model.safetensors.index.json' \
  --include 'config.json' --local-dir "$MODEL"
run=$(date -u +%Y%m%dT%H%M%SZ)
scripts/reference/rocm.sh "$run/v2" --v2
scripts/reference/rocm.sh "$run/repeat" --v2 --teacher "/evidence/$run/v2/raw.jsonl"
root=results/reference/$run
.venv/bin/python scripts/reference/score.py "$root/v2/raw.jsonl" repeat="$root/repeat/raw.jsonl"
```

To save repeated checkpoint loads, add `--controls` to a separate repeat
invocation with output named `repeat`. It also creates sibling directories
`batch`, `chunk` and `sdpa` in that order. The latter three reuse resident
weights, reset the seed and start every window with a fresh cache. If a
control fails, preserve its directory and rerun only that variant with
the corresponding explicit flag and a fresh output path.

Native F32 dumps are normalized in FP64 on CPU. To retry projection alone,
keep the failed directory and use a new output with
`--reproject PATH_TO_ORIGINAL_HALOGEN_CAPTURE`. This checks the recorded
window IDs, row offsets and binary digests before recomputing probabilities.
