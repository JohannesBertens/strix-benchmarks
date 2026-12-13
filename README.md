# Strix benchmarks

Qwen4-35B-A3B speed and next-token quality tests for AMD Strix Halo (gfx1151). The engine recipes and reference inputs come from [llama-strix at 44f534b](https://github.com/JohannesBertens/llama-strix/tree/44f534be0e0fb2d604a65f1444328dff9355f75d).

## Quick start

Use Linux, Python 3.11 or newer, Bash, and rootless Podman with access to /dev/kfd and /dev/dri. Native engines require their own installations. Model weights stay on the host. The scripts use `$HOME/models` by default. Set `MODELS` to an absolute path to change it.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/common/verify.py
scripts/gufo/benchmark.sh --plan
MODE=mtp QUANT=q4 scripts/gufo/benchmark.sh all
```

Reserve the GPU before a real run. The scripts leave production services alone. Managed runs require port 18088 to be free and take a lock under `results/`. A different service on another port can still consume GPU memory.

Every engine directory under `scripts/` has the same two entry points.

- `benchmark.sh [all|speed|waves|kld]` defaults to all three phases for one configuration. It launches each server, checks the model list and stops the server it started. Native tests run directly. Use `--plan` to inspect the commands without starting a model.
- `start.sh [speed|waves|kld]` starts a foreground server, defaulting to the single-request profile. In a second terminal, run `benchmark.sh speed --attached` with the same environment to use it. Attached mode leaves the server running. Stop it before changing profiles or running offline KLD. The attached Crucible speed test uses HTTP, while the managed test uses native CLI timing.

```bash
MODE=mtp SLOTS=16 scripts/halogen/benchmark.sh waves
MODE=dflash2 QUANT=q8 scripts/gufo/benchmark.sh speed
QUANT=int4 MODE=mtp scripts/libstrix/benchmark.sh kld
KV=q8 scripts/mbufo/benchmark.sh all
MODE=dflash2 PRESET=vision-dflash scripts/loom/benchmark.sh all
scripts/gufo/archive/0.41.0/benchmark.sh --plan
```

## Engine profiles

The default mode is `ar`. All profiles also accept `MODE=mtp`. Gufo, Crucible, Loom and MBufo support `MODE=dflash2`. The table lists the measured versions targeted by these recipes. Supply the matching native binaries and model files when moving to another host.

| Directory | Version | Configuration and prerequisites |
|---|---|---|
| [gufo](scripts/gufo/) | 0.42.0 | Podman. `QUANT=q4` or `q8` under `unsloth-400b9113`, or `ud8` under `unsloth/Qwen4-35B-A3B-GGUF`. DFlash2 uses `gufo-dflash2`. |
| [crucible](scripts/crucible/) | 0.44.12 | Run `scripts/crucible/install.sh` for checksum-verified binaries, or set `CRUCIBLE_BIN` to their directory. Set `CRUCIBLE_MODEL` for a different EXL3 package. `FULL_HEAD=1` selects the full MTP head for native speed. |
| [halogen](scripts/halogen/) | 0.23.4 | HT4 with v2 drafter, n-gram table and tokenizer under `$HOME/halogen-models-qwen4` or `HALOGEN_MODELS`. Pull `ghcr.io/peonist-ai/halogen-flash-server:0.23.4` before offline KLD. Use `SLOTS=8` or `16` for waves. |
| [mbufo](scripts/mbufo/) | 0.48.0 | Run `scripts/mbufo/build.sh` for the pinned CLI with logits export and its Podman image. Q4_K_XL under `unsloth/Qwen4-35B-A3B-GGUF`. Default `KV=q8` because `k8v4` regressed on this model. AR uses eight slots because 16 failed. Maximum context 262,144. |
| [libstrix](scripts/libstrix/) | vLLM 0.3.3 | Resident PLE, FP8 KV, 8,192 context. `QUANT=fp8` uses Qwen FP8 MTP1207, `int4` uses asf0 GPTQ with W4 rescore. MTP uses depth two. |
| [llama.cpp](scripts/llama.cpp/) | v1.1.1 | HIP `LLAMA_SERVER`, default `$HOME/llama.cpp-vanilla/build-hip/bin/llama-server`. Same GGUF choices as Gufo. |
| [paoai](scripts/paoai/) | STRIX 1.0 | Pinned engine image, Q4 or Q8 GGUF with separate PLE table under `PaoAI/Qwen4-35B-A3B-PaoAI-STRIX-GGUF`. Four slots for waves. |
| [fastasfuck](scripts/fastasfuck/) | 1.8.0 | Strixite fork. Native q5ht4 pack under `Cheblan/faf-1207`. Eight slots. KLD sends saved token IDs and flushes slot reuse. |
| [libosmos](scripts/libosmos/) | 0.28.1 | `OSMOS_SRC` defaults to `$HOME/projects/libosmos-0281` with bin/osmos-api, osmos-serve and q4x_kld. `OSMOS_PACK` defaults to `$MODELS/osmos/qwen4-35b-a3b-fp8` with osmos.json and both model files. |
| [loom](scripts/loom/) | hrx-loom 0.3.0 | Install loom-serve on PATH and run `scripts/loom/install.sh` for the capture helper. Default Ciru MASTERCLASS v6.0. Select another package with `LOOM_MODEL` and `PRESET`. Hybrid packages use `PRESET=vision-mtp`. Generated chat packages require `MODE=ar` for KLD. |

For libosmos, the measured build used ROCm 7.14 and the following commands in the upstream checkout.

```bash
make serve api NPU_LIBS=-no-pie
hipcc -O2 -no-pie -Iinclude --offload-arch=gfx1151 tools/bench/q4x_kld.hip -Llib -losmos_hip -losmos -lhsa-runtime64 -o bin/q4x_kld
```

Each `archive/` holds older release or package launchers where a prior recipe was available. They reuse the current measurement code and select historical images, model folders or binaries. Old assets must still be installed. An archived profile does not guarantee bit-for-bit reproduction of historical defaults. The archive is empty for PaoAI and llama.cpp.

## Data and results

- `data/speed/` contains the six cold prose and code fixtures and their token IDs. Speed requests generate up to 128 tokens. The 8k libstrix profile uses only the two short prompts. Crucible CLI excludes the first token from decode. Streamed tests use observed first-text latency.
- `data/waves/` contains four prompts and expected token counts for eight waves at 2, 4, 8 and 16 clients. Each request generates up to 512 tokens. Inspect peak overlap before comparing queued and fully parallel runs.
- `data/quality.jsonl` contains 1,180 WikiText prefixes, token IDs, and held-out text. `data/bf16/` holds the original BF16 teacher and microbatch repeat, each with up to 200 token probabilities per position. The reference has 1,179 usable positions. `data/halogen-http.jsonl` is a historical cross-check used by the native driver. The local tokenizer and SHA-256 manifest make the inputs verifiable.
- `results/<engine>/<UTC timestamp>/` contains run.json and phase subfolders. Look for speed/summary.json, waves/scores.jsonl and kld/scores.json. The latter reports symmetric top-20 KL in nats, agreement, flips and confidence intervals. Check coverage.json before comparing partial captures. The scorer supports additional high-k estimates when available. Single-token KL measures the target distribution, including on draft-enabled configurations.
- Halogen measures both chunk sizes 8 and 1,024. Libosmos reloads the model for each prefix. Allow hours for these offline tests. MBufo and Loom export native logits. Intermediate dumps can consume multiple GB and are ignored by Git. Raw JSONL measurements and summaries can be committed.
- A failed phase records its error in run.json. The runner tries the remaining phases and returns a nonzero exit status for a failed or incomplete run. The CPU-only `.venv/bin/python scripts/common/smoke.py` exercises the HTTP pipeline with a simulated server and writes only under `results/simulation/`. It requires port 18088 to be free.
