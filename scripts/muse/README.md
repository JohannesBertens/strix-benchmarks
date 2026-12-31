# Muse-Glimmer 1.5 30B on Strix Halo

Each text request sends `meta-models/Muse-Glimmer-1.5-30B`. The client checks the advertised model ID. Each run records the engine, version, mode and target checksum in `results/muse-glimmer-1.5/<engine>/<UTC timestamp>/`. All six Qwen4 speed prompts fit unchanged in the [1.5 context window](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B/blob/4bc2b4050e6e7ea0d989131dbe55d7eb5b1a72aa/config.json).

The [December 31 dashboard snapshot](../../results/reference/20261231T124700Z/refresh.json) uses the [0.39.1 ROCm SDK build](#gpu-only-libosmos-0391-comparison) for libosmos speed, independent waves and target KLD. Keep the Fedora compiler control separate and check the recorded binary hashes. The original recipes below use 0.34.3.

## Selection

We looked for existing HIP launchers with a Muse graph, local chat serving, DFlash2 and native access to next-token logits. These five builds represent three runtime families. Loom and the three llama.cpp builds use the same [Unsloth UD-Q4_K_XL](https://huggingface.co/unsloth/Muse-Glimmer-1.5-30B-GGUF/tree/3fd47b689ebdc2e160b537717cae869a85e1811a) target and Q4_K_M draft. Libosmos uses [Meta's INT4-Q4_K pack](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF/tree/916bf4e6737f6e99751310a7d4c569f21da516aa). Its results include the effect of different weights.

| Engine | Reason to include |
|---|---|
| [Loom 0.3.0](https://huggingface.co/loom-fun/Muse-Glimmer-1.5-30B-UD-Q4_K_XL-loom/tree/f9c2605dc4ebf74df66d73342575b9e2718769b8) | Strix Halo Muse kernels, native DFlash2 and full-head readback |
| [libosmos 0.34.3](https://github.com/mrsirg97-rgb/libosmos/tree/ca882b33276eda59a88920c48b9050d5fe2d4267) | Dedicated Muse 1.5 W4A8 backend with Meta's native pack |
| [llama.cpp v1.2.0](https://github.com/ggml-org/llama.cpp/blob/7b923e60af99239b876f33c192b736623ab573cf/src/models/muse-glimmer.cpp) | Upstream HIP baseline with a dedicated Muse graph |
| [Strix-llama](https://github.com/halo-box/strix-llama.cpp/tree/0d74e79f9a7c06806e15ae029ca9e3b841b21031) | Halo Box build with the same model loader and native server |
| [gfx1151](https://github.com/lide4144/qwen4-gfx1151-engine/tree/4bf73a8ab3308958857085f9e465b45e565a9236) | Upstream 59b7165 plus the existing gfx1151 patch set |

[Gufo](https://gufo.blog/extensions) also lists a Loom path. We use its embed interface to measure Loom KL. We chose libosmos over a fourth llama.cpp derivative to cover a separate implementation.

## Reproduce

From the repository root, use the standard Python environments, ROCm toolchain, Gufo 0.42.0 headers and container images in [the main instructions](../../README.md) and [teacher setup](../reference/README.md). Install hrx-loom[hf] 0.3.0. Keep weights outside Git. Allow about 170 GiB for weights, raw captures and scratch space in addition to builds and download caches.

```bash
set -euo pipefail
root=${MODELS:-$HOME/models}/muse-glimmer-1.5
loom-fetch huggingface:loom-fun/Muse-Glimmer-1.5-30B-UD-Q4_K_XL-loom:chat@f9c2605dc4ebf74df66d73342575b9e2718769b8 --output="$root/loom"
bash scripts/libosmos/build.sh
(cd .cache/libosmos-0343 && python3 tools/install/osmos_install.py muse-glimmer-1.5 --models "$root/osmos" --no-build --yes)
bash scripts/llama.cpp/build.sh
for engine in gfx1151 strix-llama; do bash scripts/llama.cpp/build-fork.sh "$engine"; done
bash scripts/muse/build.sh
scripts/muse/benchmark.sh loom speed --plan
scripts/muse/suite.sh kld waves speed
```

The checked-in teacher partition suffices for student runs. To independently rebuild the teacher, download [Meta's BF16 release](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B/tree/4bc2b4050e6e7ea0d989131dbe55d7eb5b1a72aa) with `hf download meta-models/Muse-Glimmer-1.5-30B --revision 4bc2b4050e6e7ea0d989131dbe55d7eb5b1a72aa --local-dir "$root/source"` and prepare the same `.cache/kld-rocm-libs` overlay as [the Qwen ROCm script](../reference/rocm.sh). With a fresh scratch directory and an idle GPU, run `scripts/muse/teacher.sh teacher repeat chunk batch`. Run `.cache/kld-env/bin/python scripts/muse/quality.py freeze` in a fresh worktree without the published bf16-v2 directory. Generate the immutable input files with `.venv/bin/python scripts/muse/inputs.py "$root/source"` in an empty data/muse-glimmer-1.5 directory. Generators use exclusive creation to protect existing evidence.

The shared driver starts and shuts down one server at a time under the results lock. Inspect run.json and local logs on failure. Retry individual phases with `scripts/muse/benchmark.sh ENGINE PHASE`. The optional speed flag `--short` only screens candidates. Use `.venv/bin/python scripts/muse/export.py --out OUTPUT RUN_DIR ...` with the 15 completed directories for a dashboard export.

## Measurement

- Speed uses the original Qwen4 prose/code pairs, one warm-up per launch, greedy chat and three fresh launches. Each engine renders its own template. Loom and libosmos add 141 tokens and the llama.cpp builds add 152. Libosmos disables retained slots. The temporary Loom card disables both prefix and session caches. The three llama.cpp builds disable prompt caching and context shifting. Rates use client time to first text and time for the next 127 tokens. Overall rates are medians of the six case medians.
- Waves use the original four chat bodies, per-lane identifiers, a 512-token cap, four waves of two, two waves of four, one wave of eight and one wave of sixteen. Inspect actual overlap and cache counts. The Loom chat preset uses four slots. Other servers use 16. The displayed concurrency is the offered load.
- KL v2 compares target distributions before speculative decoding. The BF16 teacher uses the 12 verified 1.5 shards, Transformers eager attention and the original tokenizer without added special tokens. It predicts 512 positions per WikiText window after at least 256 context tokens, in 20 independent windows. The teacher retains 200 token IDs and one complement bucket. Student probabilities come from full logits over 202,048 tokens. For Loom, 64 padding entries at the end of the readback are excluded. The shared Qwen4 scorer computes forward KL in nats, top-1 agreement, flips with a teacher gap of at least two nats, held-out NLL and 95% intervals from 10,000 window bootstrap samples. Compare KL within this model only.

## BF16 controls

The independent repeat matched the reference on every selected distribution. Chunking at 128 tokens produced mean KL 0.001267 and changed one of 4,856 confident predictions. Batching two windows produced mean KL 0.000930 with zero confident flips. The reported KL values include this numerical sensitivity. The [manifest](../../data/muse-glimmer-1.5/bf16-v2/manifest.json) records the software versions, hashes, intervals and control scores.

### GPU-only libosmos 0.39.1 comparison

Keep the original 0.34.3 build for historical runs. Use the ROCm SDK under `$HOME/rocm/rocm` with the existing model, draft and BF16 reference. For the Fedora compiler control set `MUSE_SDK=0` for both build and run. The two builds use separate directories. Version 0.39.1 explicitly disables prompt caching and slot retention. Install the optional vision projector in the usual libosmos download cache. The separate vision check uses the Fedora GNOME Calculator and Chess 128 px PNG icons, hashes both files and saves responses. Its two inputs are smoke checks only. The bounded Tool Eval run borrows the prior capture's sampling and tool settings and records the new engine commit separately.

```bash
export MUSE_OSMOS_VERSION=0.39.1 MUSE_SDK=1
scripts/muse/build-0391.sh
hf download meta-models/Muse-Glimmer-1.5-30B-GGUF mmproj-Muse-Glimmer-1.5-30B-INT4.gguf \
  --revision 916bf4e6737f6e99751310a7d4c569f21da516aa \
  --local-dir "${MODELS:-$HOME/models}/muse-glimmer-1.5/osmos/.hf/meta-models--Muse-Glimmer-1.5-30B-GGUF"
scripts/muse/benchmark.sh libosmos speed --short
scripts/muse/benchmark.sh libosmos speed
scripts/muse/benchmark.sh libosmos waves
scripts/muse/benchmark.sh libosmos kld
.venv/bin/python scripts/common/vision_probe.py muse
.cache/quality/teb/bin/python scripts/quality/tools.py results/muse-glimmer-1.5/libosmos/20261226T052710.758431Z bounded muse
```
