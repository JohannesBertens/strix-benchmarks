# Quality reference

The [v2 teacher](../../data/bf16-v2/teacher.jsonl.gz) is a gzip copy of the complete Transformers capture. Its [manifest](../../data/bf16-v2/manifest.json) records the model revision, shard hashes, generator commit, runtime and uncompressed SHA-256. Use `data/bf16-v2/teacher.jsonl.gz` directly as the teacher argument to score.py or native.py.

## Managed engine runs

Use the repository's normal `benchmark.sh kld` or `benchmark.sh all` entry points.
The current full-logit adapters default to v2. FastAsFuck and Super Roc expose
only top-k through the benchmark adapters and use v1. Older version pins
also default to v1. An unsupported explicit `KLD_VERSION=v2` fails before launch.
To repeat an older ranking, set `KLD_VERSION=v1` on engines with a legacy collector and match
the historical launch settings, including `KV=fp8` on libstrix. Only v1 HTTP
collectors support attached KLD.

Install the reference environment once. The root virtual environment still
runs the common driver. Set `KLD_PYTHON` to an absolute interpreter path if
the reference environment is elsewhere.

```bash
uv venv --python 3.12 .cache/kld-env
uv pip install --python .cache/kld-env/bin/python -r scripts/reference/requirements.txt
.cache/kld-env/bin/python scripts/reference/test_quality.py
MODE=ar scripts/libstrix/benchmark.sh kld --plan
MODE=ar scripts/libstrix/benchmark.sh kld
```

Allow about 20 GB per capture for local logits. Use a fresh run directory
for each experiment. The driver holds the benchmark lock through export,
projection and scoring. It verifies the frozen teacher before export, scores
all 10,240 positions or fails, and records the protocol in `run.json`.
Inspect `kld/coverage.json`, `kld/scores.json` and `kld/raw.jsonl`. Keep
`work/` private. Native target-model passes run in AR, even for a speed
configuration using drafting. Loom retains its package preset. These scores
do not assess draft acceptance or free-running answer quality.

| Engine | v2 export and prerequisites |
|---|---|
| libstrix | The pinned 0.3.4 image provides the prompt scorer. The adapter verifies its source hash and mounts a temporary copy that also saves the logits. Each request must have the exact IDs and zero reused tokens. All top choices and target log probabilities are cross-checked against the HTTP response. |
| Halogen | One native ppl pass per window at chunk 1,024. The original v1 chunk comparison remains available. |
| Gufo | Build the 0.43.0 probe below. It runs the native target prefill in a new session per window, with the same GGUF selection as the launcher. |
| libosmos | Rebuild with `scripts/libosmos/build.sh` to enable `--full`. The resident helper keeps weights loaded and creates a new sequence for every window. Cold and equivalence controls apply to v1. |
| llama.cpp | Supply the matching C++ headers and shared libraries for `LLAMA_SERVER`. The helper compiles with C++17 against the library in the server directory. Set `LLAMA_SRC` when the build lives outside the source tree. |
| Hon6, Strix-llama, gfx1151 | Build each fork separately. The shared llama.cpp collector compiles against the selected fork's headers and shared library. |
| Snailbrainx Gufo | Build the patched server and native Gufo probe together. |
| Brane, Strix-Qwen4, Abyss, ugollm | Native v2 only. Each window starts at position zero. Brane processes four observed IDs in a causal batch. Its AR server commits one row per step because the original single-token NVFP4 kernel cannot consume G34Mix. ugollm replays individual IDs. Strix-Qwen4 and Abyss export prefill logits from their perplexity paths. See the [build steps](../../ENGINE-SURVEY.md). |
| PaoAI | Run `scripts/paoai/build-v2.sh`. The pinned 2.3.0 image supplies the GPU runtime and libllama. The 35B source tag supplies headers for a causal reader with explicit token positions, separate PLE and F16 KV on STRIX 1.0. |
| Crucible | The pinned Qwen4 CLI exports one next-token logit vector per prefix. Each group of up to 256 jobs shares one load. |
| Loom | Run `scripts/loom/install.sh` for the single-row helper. It consumes one exact prefix per position and checks the greedy selection. The CROWN package omits unused padding IDs. Every selected ID and target must exist in the native vocabulary. |

Crucible and Loom need 10,240 independent prefills. Their KLD runs can take
considerably longer than the 20 full-window passes used elsewhere.
Use the same teacher digest and compare like execution settings. The
repeatability limits below still apply.

### Gufo probe setup

The pinned Gufo checkout can be shared with Loom. Set `GUFO_SRC` to use
another checkout containing commit `b4ffa663343bc76d565d554a91a4985e8fe005e7`.
The build exports a separate source tree, uses the host Cargo toolchain
and compiles the HIP probe in the existing Fedora ROCm build image. The
image contains build tools only. No archived inference engine runs.
Set `GUFO_BUILD_IMAGE` at build and measurement time to override the tag.

```bash
git clone --depth 1 --branch v0.43.0 https://github.com/gufo-org/gufo .cache/gufo-0.43.0
podman build -t localhost/mbufo-build:1213 scripts/mbufo/archive/0.48.0
scripts/gufo/build-v2.sh
QUANT=q4 scripts/gufo/benchmark.sh kld
```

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

### Independent repeats

Run the same launch in fresh processes. Supply at least two distinct complete
v2 captures from the same engine, weights, mode, KV and chunk settings.

```sh
.venv/bin/python scripts/reference/repeat.py RUN1/kld/raw.jsonl RUN2/kld/raw.jsonl RUN3/kld/raw.jsonl
```

Check configuration and process independence in the run manifests. The tool
validates rows, measures KL to the teacher for each run, and averages the
two KL directions for every pair on the teacher's 200 IDs plus tail. It
counts changes of the full-vocabulary argmax separately, including changes
where the teacher's margin was at least two nats. Intervals resample windows,
so they describe sampling uncertainty across text, not variation across runs.

### Official FP8 weight control

Use the original Qwen snapshot pinned in `fp8-checkpoint.json`, with its
config, index and 33 safetensors files. This run checks every digest. Budget
about 160 GiB of temporary disk for the converted model and mapped embedding.

```sh
run=$(date -u +%Y%m%dT%H%M%SZ)
MODEL=$HOME/models/Qwen/Qwen4-35B-A3B-FP8-96ea0a85-original \
  scripts/reference/rocm.sh "$run/transformers-fp8" --v2 --fp8 \
  --teacher /work/data/bf16-v2/teacher.jsonl.gz
.venv/bin/python scripts/reference/score.py data/bf16-v2/teacher.jsonl.gz \
  fp8="results/reference/$run/transformers-fp8/raw.jsonl"
```

This isolates weight quantization. Transformers dequantizes expert matrices
with their 128×128 block scales, and the PLE table uses its scalar scale.
The converter restores the BF16 checkpoint's fused expert layout. The
teacher's BF16 execution, KV, eager attention, batch and input schedule
are reused. Native FP8 activation quantization and serving kernels are
outside this control. A difference from a server can also reflect a different
checkpoint. Compare tensor contents before drawing conclusions about kernels.

### Multi-key retrieval

`MODE=ar scripts/libstrix/benchmark.sh needle --multi` runs three independent
prompts on one server at 256, 512 and 1024 Ki tokens, reserving 1024 tokens
for overhead. Use `--multi 512` to retry just that size. Each seed-zero
prompt places distinct eight-digit codes near 10%, 50% and 90% of a
repeated filler text. The question requests the middle, last and first
codes in that order. The size changes both the initial text and the codes.
Each `multi-*k` directory records prompt digest, actual token offsets,
reply, individual hits, all-key recall, order and exact format after trimming
outer whitespace. This is a retrieval diagnostic with one trial per size.
The default single-key fixture and its historical scores stay separate.

### Paired long continuations

This separate diagnostic builds six token windows from the checksummed speed
fixtures. Remove the chat wrappers and speed tasks and join the 32K and
128K prose bodies for sufficient length. Append WikiText window 0 from
v2 to prose and a frozen 629-ID C++ file to code. The latter is
`scripts/llama.cpp/v2.cpp` at commit `b3ad8e5`, encoded once with
`data/tokenizer.json` and no special tokens. Reject any 32-ID target
span already present in the prefix. This measures sensitivity to the
length of preceding synthetic content, without requiring the model to
retrieve a distant fact. The first pilot scored speed instructions
and is supported by the scorer only for historical comparison.

For prose and code separately, hold the final 128
target IDs fixed and vary the preceding history through 4096, 32768 and
131072 IDs. The first prediction uses the last prefix logit. Subsequent
predictions use the ground-truth continuation. These synthetic texts reuse
targets across lengths, so report each workload and depth separately.
Do not pool them into the v2 leaderboard or infer a population interval.

```sh
run=$(date -u +%Y%m%dT%H%M%SZ)
root=results/reference/$run
scripts/reference/rocm.sh "$run/long-bf16" --long --chunk 256
teacher=$root/long-bf16/raw.jsonl
OMP_NUM_THREADS=4 .cache/kld-env/bin/python scripts/reference/native.py \
  "$teacher" "$root/long-halogen" --long --halogen --chunk 1024
.venv/bin/python scripts/reference/long_context.py "$teacher" "$root/long-halogen/raw.jsonl"
```

Record chunk sizes because they can affect numerics. For other native engines
use `--long --dumps DIR` with `window-W.ids.json` containing the complete
ID array and `window-W.bin` containing the final 128 causal rows, each
248320 little-endian FP32 logits. The first row predicts the first held-out
ID. The long fixture digest is checked independently of v2.

### Libstrix embedding control

Compare the local repack against the pinned source before attributing a
score to FP8 precision. The audit checks the indexed tensors, leaves MTP
differences untouched, rejects other non-embedding differences and creates
a new directory with only differing PLE tensors replaced. Use a fresh
destination. The default launcher continues to use the original repack.

```sh
q=$HOME/models/Qwen/Qwen4-35B-A3B-FP8
.venv/bin/python scripts/reference/ple_control.py "$q-96ea0a85-original" \
  "$q-mtp1207" "$q-mtp1207-ple-control" >ple-audit.json
MODE=ar QUANT=fp8-ple-control KV=auto scripts/libstrix/benchmark.sh kld
```

For the cache comparison rerun with `KV=fp8`. Use the same AR mode and
engine build for both checkpoint variants.

On Strix Halo the GPU and CPU share physical memory. Long CUDA/ROCm
captures cap the PyTorch allocator at the smaller of 88 GiB and 90% of
device memory, release unused blocks above 90% of this cap and log memory
every 4096 IDs. This leaves space for the host and mapped PLE lookups.
A process killed before completing all six windows leaves a partial capture.
The long scorer rejects it. Retry in a fresh directory.
