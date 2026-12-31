# Strix benchmarks

This project measures local LLM speed, concurrent serving, next-token divergence and task accuracy on AMD Strix Halo (gfx1151). Start with the [dashboard](https://strix.jreb.nl/), [quick start](#quick-start), [benchmark schedules](OPTIMIZATION.md) or [earlier measurements](#earlier-measurements).

## Current comparisons

The [December 31 run manifest](results/reference/20261231T124700Z/runs.json) selects the recent measurements in the [dashboard update](results/reference/20261231T124700Z/refresh.json). It supplements the earlier datasets. The [December 30–31 report](results/reference/20261230T201942Z/report.md) documents build selection and cold-cache controls. Later captures add concurrency and KLD where available.

| Model | Builds and guide | Evidence under `results/` |
|---|---|---|
| Qwen4 35B A3B | [Halogen 0.27.0 HT4, 0.27.1 HT5 and Crucible 0.63.0 EXL3](scripts/halogen/CHECKPOINTS.md) | `<engine>/<UTC>/` |
| Qwen3.8 27B | [Halogen 0.27.1 HT4 MTP](scripts/halogen/CHECKPOINTS.md), dense model with its own view | `qwen3.8-27b/halogen/<UTC>/` |
| Qwen3.8 Flash-Next | [Halogen, Crucible and Gufo](scripts/flash-next/README.md), [FAF](scripts/alternatives/README.md) | `qwen3.8-flash-next/` |
| NemoChonk Nano 95B A7B Preview | [Eight profiles](scripts/nemochonk/README.md), including Crucible 0.63.0 and Loom Q4 | `nemochonk/` |
| Muse-Glimmer 1.5 | [Five engines](scripts/muse/README.md), including libosmos 0.39.1 ROCm SDK | `muse-glimmer-1.5/` |
| Mistral 5 Flash | [Loom MASTERCLASS and CROWN](scripts/flash/README.md) | `mistral-5-flash/` |
| Hy4.1 Flash | [WarpGrid](scripts/hy41/README.md) and [libosmos](scripts/alternatives/README.md) | `hy41/` |
| DeepSeek V4.1 Flash 1214 | [HTR 0.0.7](scripts/htr/README.md) and [Loom](scripts/alternatives/README.md) | `deepseek-1214/` |

On Qwen4 HT5, MTP and DFlash2 each matched their same-build AR control on 18/18 completions. Crucible EXL3 DFlash2 matched 6/18. These are exact-output checks. The [task suite](scripts/quality/README.md) and Tool Eval Bench with Hard Mode measure different capabilities. The dense 27B model needs its own teacher. Keep its scores separate from Flash-Next.

## Dashboard updates

1. Inspect completed phases, per-request cache counters, prompt lengths and build IDs. Retain the original evidence for each version. The default Qwen4 speed ranking uses the median of six prompt medians across three launches.
2. For the December refresh workflow, copy the [run manifest](results/reference/20261231T124700Z/runs.json) into a **new** UTC directory under `results/reference/`. Update the selected run IDs and run `.venv/bin/python scripts/common/refresh.py "$folder"` with that directory as `folder`. This exporter covers the listed release families. Use the individual model guides for other datasets.
3. Link KLD only to the same build, target weights, KV setting and reference protocol. Match concurrency by mode, slots and workload. Report observed overlap. Keep one-launch independent waves separate from three-launch matched controls. Show `na` for missing measurements and omit those chart points. Reserve `OOM` for documented memory failures.
4. For authorized publication, review and sanitize the evidence, publish it separately from PRs, then pin the dashboard to the evidence commit. Update the existing model rankings, graphs and source links in place. Replace older versions of equivalent configurations, retain distinct modes and quants, and keep historical evidence accessible. Keep incomplete quality experiments out of the public scores.

## What to look at

| Question | Measurement | Where to look inside a run |
|---|---|---|
| How fast is one request? | Prompt processing and generation in tokens per second for prose and code | `speed/summary.json` |
| How well does the server handle simultaneous requests? | Aggregate decode, end-to-end throughput, time to first token and observed overlap | `waves/scores.jsonl` |
| How close are predictions to the reference? | Protocol-specific KL divergence, top-choice agreement and high-confidence disagreements | `kld/scores.json` and, where available, `kld/coverage.json` |
| How well does the model solve tasks or call tools? | [Task accuracy and Tool Eval Bench](scripts/quality/README.md), scored separately | `quality/` and `tools/` |
| Can it retrieve a key buried in a long prompt? | Time to first text and whether the answer contains only the requested key | `needle/needle.json` |

Start with `results/<engine>/<UTC timestamp>/run.json`. Check the model, quantization, mode, slot count, prompt cache usage and completed phases before comparing runs. Higher throughput is better. Lower latency and divergence are better. Check the KLD version and teacher before comparing scores. NemoChonk uses a native MXFP4 reference. Muse and Qwen4 have separate BF16 teachers. The v2 BF16 controls measure identical-run repeatability and sensitivity to execution changes. This quality test covers the next token, so it cannot establish the correctness of a whole answer.

The [engine profiles](#engine-profiles) describe the launchers in `scripts/`. The [data guide](#data-and-results) explains the fixed inputs in `data/` and the evidence under `results/`.

Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a PR. Contributions are limited to one engine’s startup parameters or one benchmark behavior. Maintainers publish results separately. Coding agents should start with [AGENTS.md](AGENTS.md).

## Quick start

Use Linux, Python 3.11 or newer, Bash, and rootless Podman with access to /dev/kfd and /dev/dri. Native engines require their own installations. Model weights stay on the host. The scripts use `$HOME/models` by default. Set `MODELS` to an absolute path to change it.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/common/verify.py
MODE=mtp QUANT=q4 scripts/gufo/benchmark.sh speed --plan
```

The commands above perform setup and validation only. For a real run, first confirm authorization and check resource use from the repository root. Inspect other serving ports and workloads as well.

```bash
ss -ltn 'sport = :18088'
fuser -v /dev/kfd /dev/dri/render*
cat /sys/class/drm/card*/device/gpu_busy_percent
free -h
df -h . "$HOME/models"
```

Before running `all` or `kld`, follow the [quality setup by engine](scripts/reference/README.md#managed-engine-runs). Full-logit adapters require the separate reference Python environment and their native capture tools.

For a daily screen, use `speed --short`. It launches once, warms up once and requests 128 tokens each on the fixed 4K prose and code fixtures. The driver excludes these runs from repeated speed comparisons. Halogen keeps prompt lookup on and the optional block drafter off by default in MTP mode. To enable its mixed drafter, point `HALOGEN_DF2_FILE` at the [Qwen4 block drafter](https://huggingface.co/peonist-ai/halogen-qwen4-35b-a3b-ht4/blob/main/qwen4-35b-a3b-dflash2-mixed.hgn) on the host.

```bash
MODE=mtp scripts/halogen/benchmark.sh speed --short
MODE=mtp HALOGEN_DF2_FILE="$HOME/halogen-models-qwen4/qwen4-35b-a3b-dflash2-mixed.hgn" scripts/halogen/benchmark.sh speed --short
MODE=dflash2 scripts/crucible/benchmark.sh speed --short
```

Reserve the GPU before a real run. The scripts leave production services alone. Managed runs require port 18088 to be free and take a lock under `results/`. A different service on another port can still consume GPU memory.

Most Qwen4 engine wrappers provide these two entry points. Other models use the drivers in [their guides](#current-comparisons).

- `benchmark.sh [all|speed|waves|kld]` defaults to all three phases for one configuration. It launches each server, checks the model list and worker readiness and stops the server it started. Native tests run directly. Use `--plan` to inspect the commands without starting a model.
- `start.sh [speed|waves|kld]` starts a foreground server, defaulting to the single-request profile. In a second terminal, run `benchmark.sh speed --attached` with the same environment to use it. Attached mode leaves the server running. Stop it before changing profiles or running offline KLD. Attached speed tests run one warmed suite and are excluded from repeated comparisons.

```bash
# Limit offered concurrency to 2, 4 and 8 clients. Omit WAVE_MAX to include 16.
MODE=mtp WAVE_MAX=8 SLOTS=16 scripts/halogen/benchmark.sh waves
MODE=dflash2 QUANT=q8 scripts/gufo/benchmark.sh speed
QUANT=int4 MODE=mtp scripts/libstrix/benchmark.sh kld
MODE=dflash2 PRESET=vision-dflash-1m-c8 scripts/loom/benchmark.sh all
scripts/gufo/archive/0.41.0/benchmark.sh --plan
```

## Measuring speed

**Cold runs require zero prompt reuse.** Disable prompt caching, disk restoration, session replay and retained slots where applicable. Verify the counters on every measured request. Keep missing counters distinct from zero. Keep cache probes, warm conversations and vision checks outside the speed rankings.

A standard full Qwen4 managed speed test launches a fresh server three times. After each readiness check, the client sends one fixed warm-up request with a 16-token limit, then measures each fixture once. Warm-up evidence goes to `speed/warmup.jsonl`. Each launch has its own `speed/run-N/` directory. All measured responses go to `speed/speed.jsonl` with a repeat number. Waves, KLD and retrieval keep their existing schedules.

All speed tests use HTTP streaming. Client prefill divides the reported prompt token count by elapsed time from request start to first text. Decode divides the reported completion count minus one by elapsed time from first to last text. Streaming can group multiple tokens in one chunk. These rates include transport effects and should be compared only with runs using this protocol.

`speed/summary.json` reports per-fixture median rates, observed min–max ranges, sample counts and whether generated text matched across repeats. Compare two completed managed runs with the same configuration using the engine wrapper, for example

```bash
scripts/gufo/benchmark.sh --compare-speed "$OLD_RUN_DIR" "$NEW_RUN_DIR"
```

The comparison reports percentage changes between matched medians and flags overlapping ranges. Three samples give a descriptive spread. They cannot establish statistical significance. Check model, quantization, version, drafting settings and power state before interpreting changes.

`run.json` includes the initial and final power profile, CPU policy and power limits where readable. `telemetry.jsonl` records available AMD temperatures, clocks and power readings about once per second throughout the run. The summary includes sensor ranges and sample count. Missing sensors are omitted and unavailable settings are null. The runner never changes power settings.

On Strix Halo, a loaded `ryzen_smu` driver with a readable `/sys/kernel/ryzen_smu_drv/pm_table` allows the runner to record STAPM, fast PPT, slow PPT and APU slow PPT in `power_limits_w`, plus `core_temp_limit_c`. The reader supports PM table version `0x64020c` (3,664 bytes), using the [RyzenAdj v0.19.0 field offsets](https://github.com/FlyGoat/RyzenAdj/blob/v0.19.0/lib/api.c). The benchmark needs no sudo privileges. If the driver is absent after a reboot or the table layout is unknown, the runner still checks standard Linux power limits.

## Engine profiles

The table lists the versions targeted by the default Qwen4 launchers. For December 31 builds use the [explicit version overrides](scripts/halogen/CHECKPOINTS.md). The common driver defaults to `ar`. Use `MODE=mtp` where supported. Gufo, Crucible and Loom support `MODE=dflash2`. Supply the matching native binaries and model files when moving to another host.

| Directory | Version | Configuration and prerequisites |
|---|---|---|
| [gufo](scripts/gufo/) | 0.43.0 | Podman. `QUANT=q4` or `q8` under `unsloth-400b9113`, or `ud8` under `unsloth/Qwen4-35B-A3B-GGUF`. DFlash2 uses `gufo-dflash2`. |
| [crucible](scripts/crucible/) | 0.51.2 | Run `scripts/crucible/install.sh` for a checksum-verified server and the native Qwen4 CLI compiled from the matching source tag, or set `CRUCIBLE_BIN` to their directory. Set `CRUCIBLE_MODEL` for a different EXL3 package. Speed uses the HTTP server. `FULL_HEAD=1` selects the full MTP head for speed. |
| [halogen](scripts/halogen/) | 0.23.11 | MTP uses the image’s default prompt lookup. Earlier measurements with `HALOGEN_PLD=0` used different drafting settings. HT4 with v2 drafter, n-gram table and tokenizer under `$HOME/halogen-models-qwen4` or `HALOGEN_MODELS`. Pull `ghcr.io/peonist-ai/halogen-flash-server:0.23.11` before offline KLD. Use `SLOTS=8` or `16` for waves. |
| [libstrix](scripts/libstrix/) | vLLM 0.3.4 | Resident PLE. `KV=auto` uses model-dtype KV (BF16 on Qwen FP8). Set `KV=fp8` for the FP8 cache control. Context is 262,144 for speed, 8,192 for waves and KLD, and 1,048,576 for retrieval. `QUANT=fp8` uses Qwen FP8 MTP1207, `int4` uses asf0 GPTQ with W4 rescore. MTP uses depth two. |
| [llama.cpp](scripts/llama.cpp/) | v1.2.0 | HIP `LLAMA_SERVER`, default built by `scripts/llama.cpp/build.sh`. Same GGUF choices as Gufo. |
| [paoai](scripts/paoai/) | 2.3.0 | Run `scripts/paoai/build-v2.sh` for full logits. Pinned engine image, STRIX 1.0 weights, Q4 or Q8 GGUF with separate PLE table under `PaoAI/Qwen4-35B-A3B-PaoAI-STRIX-GGUF`. Four slots for waves. |
| [fastasfuck](scripts/fastasfuck/) | 1.8.0 | [Native Q5HT4](scripts/fastasfuck/README.md) under `Cheblan/faf-1207`. The shipped two-stage heads and suffix drafting are enabled where applicable. Calibration files persist under `.cache/fastasfuck`. Eight slots for waves. KLD sends saved token IDs and flushes slot reuse. |
| [libosmos](scripts/libosmos/) | 0.34.3 | `OSMOS_SRC` defaults to `.cache/libosmos-0343` with bin/osmos-api, osmos-serve, kld_resident and q4x_kld. `OSMOS_PACK` defaults to `$MODELS/osmos/qwen4-35b-a3b-fp8` with osmos.json and both model files. |
| [loom](scripts/loom/) | hrx-loom 0.3.0 | Install loom-serve on PATH and run `scripts/loom/install.sh` for the capture helper. Default Ciru CROWN under `ciruai/Qwen4-35B-A3B-Ciru-CROWN`. AR uses four rows and 4,096-token prefill outside waves by default. Set `SMALL_PREFILL=0` for the publisher’s AR sizing. The offline reader still uses the Gufo 0.42.0 ABI. Select another package with `LOOM_MODEL` and `PRESET`. Use the `archive/ciru-v6.1` wrappers for MASTERCLASS v6.1. Hybrid packages accept MODE=auto and use `PRESET=vision-mtp`. Generated chat packages require `MODE=ar` for KLD. |

See the [Strix Halo engine survey](ENGINE-SURVEY.md) for published speeds,
workload differences, build steps and weight paths for Strix Halo Engine Lab, Brane, Strix-Qwen4,
Abyss, ugollm, Hon6, Strix-llama, gfx1151, Snailbrainx Gufo, Super Roc and
the Ciru Super Loom profile. Skip [Engine Lab](scripts/strix-lab/README.md) while its AR server uses serial prefill. Use the individual `kld` and `speed` phases.

Use `VERSION=0.34.2` for the previous libosmos build and its benchmark commands. The default is 0.34.3. Run `MODE=mtp scripts/libosmos/benchmark.sh agents` for the seeded native 4 × 8 turn workload. It uses 64K context per lane and disables disk slots.

Run `scripts/libosmos/build.sh` to build the pinned upstream API, worker and logit reader for gfx1151. Set `ROCM_PATH` to override `$HOME/rocm/rocm`.

### Cold libosmos runs

The speed launcher disables saved slots in its per-run config. The [December MTP comparison](results/audit-20261213/UPDATE.md) disabled conversation caching on both versions. A new server can reuse prompts saved on disk. To reproduce the comparison, copy the pack’s `osmos.json` into a separate directory, keep the model and engram paths absolute, and set `"slots": {"keep": false}` in the copy. Point `OSMOS_PACK` at that directory. This leaves the original pack and saved conversations intact. `OSMOS_COLD` controls the KLD reader only.

This example assumes the copy is in `.cache/libosmos-cold/`. With both builds installed and the GPU reserved, run from the repository root.

```bash
export OSMOS_PACK="$PWD/.cache/libosmos-cold"
for phase in waves speed; do
  MODE=mtp scripts/libosmos/archive/0.29.0/benchmark.sh "$phase"
  MODE=mtp scripts/libosmos/benchmark.sh "$phase"
done
MODE=mtp scripts/libosmos/benchmark.sh waves
```

Check for `cached: 0` on all 18 measured requests and all six summary rows and `cached_tokens: 0` with `cache_unreported: 0` at every concurrency level.

### Offline scoring and retrieval

For legacy libosmos KLD (`KLD_VERSION=v1`), `scripts/libosmos/build.sh` builds a resident worker that loads the model once. Each prefix gets a new sequence with no shared KV state. The worker reads only the target position and preserves the standalone tool’s log-probability format. The runner uses the slower standalone CLI if the worker is absent or `OSMOS_COLD=1` is set. Set `OSMOS_VALIDATE=1` to compare the first and longest prefixes against the standalone CLI automatically. For a larger set of controls, set `OSMOS_CHECK_REFS` to a standalone capture’s `kld/work/ref` directory. Every matching control must be byte-identical before scoring begins. The check saves hashes in `kld/equivalence.json`.

The separate `needle` phase repeats the 1,048,032-token lookup from `data/retrieval/` on Gufo, Halogen, PaoAI, FastAsFuck, libosmos, libstrix, Loom or native Crucible AR. Run it explicitly, for example `MODE=mtp scripts/halogen/benchmark.sh needle`. Inspect `needle/needle.json` for both retrieval and exact-answer success.

The libstrix retrieval profile uses one sequence, eager execution and 4,096-token prefill chunks. Its cache budget is 22 GiB for model dtype and 12 GiB for FP8. For this phase only, FP8 uses `STRIX_QSA_MIN_ROWS=4097` so the attention kernel can read FP8 pages directly. The standard path that expands pages to BF16 triggered the 9 GiB host memory guard on the million-token prompt. Compare these retrieval results as complete profiles since they also use different attention kernels.

**Libstrix FP8 checkpoint check.** The local MTP1207 repack had six mismatched embedding tensors. [Restoring those tensors](results/reference/20261216T132017Z/report.md) reduced BF16-KV KL from 0.043583 to 0.028136. For new comparisons on this host use `QUANT=fp8-ple-control` after the [checkpoint audit](scripts/reference/README.md#libstrix-embedding-control). Keep `QUANT=fp8` for the historical repack. Verify your own copy before assuming the same issue.

Libstrix uses the same KV setting in all four phases. The default prioritizes fidelity to the BF16 teacher. An FP8 cache can improve prompt processing and aggregate throughput. Use the same `KV` for both scores in a speed and quality comparison. The launcher disables prefix caching. The driver requires all six cold prompts in full, 128 generated tokens each, and zero cache hits on the current release. `scripts/libstrix/short.py` remains available for a standalone 4K-only check.

```bash
QUANT=fp8 MODE=ar scripts/libstrix/benchmark.sh all
KV=fp8 QUANT=fp8 MODE=ar scripts/libstrix/benchmark.sh all
```

Each `archive/` holds older release or package launchers where a prior recipe was available. They reuse the current measurement code and select historical images, model folders or binaries. Old assets must still be installed. An archived profile does not guarantee bit-for-bit reproduction of historical defaults. The archive is empty for llama.cpp.

## Archived engines

[MBufo](scripts/mbufo/README.md) is paused because inference slows down above 256k tokens (262,144 tokens). The active suite skips it. Prior speed, retrieval and KLD results remain available for historical comparison. The last run used a 253,391-token retrieval prompt. It did not measure throughput above the limit.

## Data and results

- `data/speed/` contains the six cold prose and code fixtures and their token IDs. Speed requests generate up to 128 tokens. All active engines run the six fixtures. Tier labels are approximate. The longest code prompt contains 175,533 Qwen tokens.
- HTTP speed runs fail if any response reports cached prompt tokens. The runner preserves `speed/speed.jsonl` and records the error in `run.json`. Check the cache settings and retry only `speed`. In successful summaries, `cached: 0` means every repeat reported zero cache hits. A null or missing value means at least one repeat did not report cache use.
- To measure raw continuations on the same top ten, use `WAVE_MAX=8 WAVE_PROFILE=32k` for exactly 32,768 input and 2,048 output tokens. Repeat with `WAVE_MAX=8 WAVE_PROFILE=control` for exactly 3,182 input and 512 output tokens. Both use the same context allocation and continuation points. This workload supports Crucible, Gufo, Halogen and Loom. The client rejects early stops and records a SHA-256 digest per prompt. Regenerate the comparison with `.venv/bin/python scripts/common/compare_waves.py results/reference/20261217T200401Z`.
- Rebuild the top-ten table with `.venv/bin/python scripts/common/concurrency.py results/reference/20261217T200401Z`. The table uses `wave-runs.json` to match each speed run to a fresh `WAVE_MAX=8` capture with the same build and profile.
- `data/waves/` contains four prompts and expected token counts for eight waves at 2, 4, 8 and 16 clients. Each request generates up to 512 tokens. Inspect peak overlap before comparing queued and fully parallel runs. In `waves/scores.jsonl`, each concurrency level reports the number of requests with cache hits (`cached_requests`), the number missing cache counts (`cache_unreported`) and the total reused prompt tokens (`cached_tokens`). The total is null if any request lacks a count. Exclude hits and unreported counters from verified cold rankings. Label intentional reuse experiments separately.
- [KLD v2](scripts/reference/README.md) is the default for current Crucible, Gufo, Halogen, libosmos, libstrix, llama.cpp, PaoAI, Loom and the additional full-logit adapters in the survey. The [Transformers BF16 teacher](data/bf16-v2/manifest.json) covers 10,240 teacher-forced targets from 20 tokenized windows. It uses a shared partition of 200 token IDs and the residual probability. FastAsFuck and Super Roc use v1. Use `KLD_VERSION=v1` for historical comparisons where supported. Keep the two protocols in separate rankings.
- `data/quality.jsonl` contains 1,180 WikiText prefixes, token IDs, and held-out text. `data/bf16/` holds the [llama.cpp b13193 BF16 teacher and microbatch repeat](scripts/reference/README.md), each with up to 200 token probabilities per position. The reference has 1,179 usable positions. `data/halogen-http.jsonl` is a historical cross-check used by the native driver. The local tokenizer and SHA-256 manifest make the inputs verifiable.
- `results/<engine>/<UTC timestamp>/` contains run.json and phase subfolders. Look for speed/summary.json, waves/scores.jsonl and kld/scores.json. For v2 the score includes teacher-to-student KL, top-1 agreement, confident flips, target NLL and per-window values. For v1 it reports a directional top-20 KL approximation in nats, agreement, flips and confidence intervals. Check coverage.json before comparing partial captures. The v1 validation requires all 1,180 responses and a distribution on every one of the 1,179 usable teacher positions. The scorer supports additional high-k estimates when available. Single-token KL measures the target distribution, including on draft-enabled configurations.
- Halogen uses chunk 1,024 for v2 and measures both 8 and 1,024 for v1. Budget by protocol and build. Legacy per-prefix timings do not predict the v2 windowed runtime. Loom exports native logits. Intermediate dumps can consume multiple GB. Git keeps raw JSONL, summaries and other evidence visible. Binary dumps, launch logs and temporary model copies are ignored. Maintainers check for local paths and private data before publishing.
- A failed phase records its error in run.json. The runner tries the remaining phases and returns a nonzero exit status for a failed or incomplete run. The CPU-only `.venv/bin/python scripts/common/smoke.py` exercises the HTTP pipeline with a simulated server and writes only under `results/simulation/`. It requires port 18088 to be free.

## Earlier measurements

The [Mistral 5 Flash 422B A24B speed results](results/mistral-5-flash/speed.json) compare [Ciru MASTERCLASS and CROWN](scripts/flash/README.md) with Loom MTP-3. Across six prompt medians, MASTERCLASS reached 25.37 decode and 458.07 prefill tokens/s. CROWN reached 21.19 and 454.87 respectively. Both completed three cold launches per prompt. CROWN used smaller memory slabs and available memory fell to 517 MiB. See also the [Qwen3.8 Flash-Next engine research](research/qwen3.8-flash-next.md).

The [Qwen3.8 Flash-Next results](results/qwen3.8-flash-next/speed.json) compare [three configurations](scripts/flash-next/README.md). Halogen led with 82.18 decode and 2,063.43 prefill tokens/s. Crucible reached 73.79 and 2,015.68, and Gufo reached 63.32 and 2,050.23 respectively.

The [additional speed runs](research/alternative-speed-20261228.md) cover Qwen3.8 FAF, Hy4.1 libosmos and DeepSeek Loom. Recompute all ten Flash speed profiles from saved requests with `.venv/bin/python scripts/common/check_flash.py`. See the [Flash Next concurrency and KL instructions](scripts/flash-next/README.md#concurrent-requests) for the corresponding Qwen4 workloads.

The [Hy4.1 Flash results](results/hy41/speed.json) reached 49.62 decode and 885.95 prefill tokens/s with [WarpGrid v0.12.0 FITQ 2.0](scripts/hy41/README.md). One active client used a server configured with four 262,144-token slots. The longest measured input had 146,670 tokens.

The [December 27 Tool Eval comparison](results/reference/20261227T021829Z/tools.md) covers 69 Standard and 40 Hard Mode scenarios per configuration. Mistral 5 Flash MASTERCLASS on Loom scored 92.66%, Qwen3.8 Flash-Next on Halogen 88.53%, and Hy4.1 Flash on WarpGrid 88.07%. All 327 scenarios were graded. The first two used low reasoning and Hy4.1 used high. See the [single-client protocol](scripts/quality/README.md#flash-tool-use-comparison).

The [December 26 quality comparison](results/reference/20261225T215937Z/quality.md) covers 2,103 prompts per model at low reasoning with two clients. [Tool Eval Bench with Hard Mode](results/reference/20261225T215937Z/tools.md) is scored separately. Server errors excluded TC-44 and TC-45 for Muse-Glimmer. See the [run instructions](scripts/quality/README.md) for generation limits and scoring.

The [December 25 stopped experiment](results/reference/20261224T211733Z/README.md) records the fresh baselines, Qwen4 low reasoning, partial NemoChonk run and per-answer timing. The [incomplete Qwen4 xhigh captures](results/reference/20261224T152704Z/README.md) are archived separately. Both experiments are excluded from the Quality tab. See also the [Flash 422B requirements](research/mistral-5-flash.md).

The [December 24 overview](results/reference/20261223T160326Z/overview.md) compares five [quality benchmarks](scripts/quality/README.md) across three models and reports speed and next-token divergence for NemoChonk UD-Q4_K_XL, Ciru MASTERCLASS and CROWN. See the [eight-profile dataset](results/nemochonk/quality-20261224.json) and [paired KL controls](results/nemochonk/sensitivity-ciru-20261224.json).

The [December 21 HT4 refresh](results/reference/20261221T104400Z/report.md) compares Halogen 0.23.11 AR, MTP and mixed drafting on the same HT4 target. MTP reached 134.7 tokens/s for single requests and 255.1 end-to-end tokens/s at 16 clients. All modes share the validated target-only KLD v2 measurement.

The [December 21 four-agent and KLD v2 comparison](results/reference/20261221T081322Z/report.md) measures Halogen 0.23.11 HT4 mixed at 64.1 seconds and libosmos 0.34.3 FP8 at 108.3 seconds. Both reused a prefix on every follow-up. Halogen generated 6.3% fewer tokens. libosmos tracked BF16 more closely across all 10,240 positions.

The [December 20 libosmos and Halogen comparison](results/reference/20261220T224042Z/report.md) measures four eight-turn conversations, independent requests at 2–16 clients and cold prompt speed. On Qwen4 FP8, libosmos 0.34.3 reduced four-agent wall time from 238.1 to 108.3 seconds with all 32 token hashes matching 0.34.2. At 16 independent clients, throughput fell from 142.2 to 137.0 end-to-end tok/s. Halogen HT4 mixed reached 243.3 with 16/16 overlap using raw continuations. See the [release analysis, model differences and reproduction steps](results/reference/20261220T224042Z/method.md).

The [December 20 release screen](results/reference/20261220T153745Z/report.md) covers 17 new Crucible and five new Halogen versions, fresh controls and four concurrency runs. Halogen 0.23.10 with the mixed drafter led the eight-client check at 224.5 end-to-end tok/s with 8/8 overlap. MTP alone reached 198.2 on the same release and 198.4 on 0.23.5. All three Halogen 0.23.10 launches per drafting mode matched the two serial completions. Crucible 0.51.2 DFlash2 differed on both prompts in all three launches. These short tests have no new KL scores. See the [pinned reproduction commands and Napkin compatibility check](scripts/screen/README.md).

See the [December 17–18 single-request matrix](results/reference/20261217T200401Z/report.md) for 37 configurations with matching KLD. The [dashboard](https://strix.jreb.nl/) includes per-prompt rates and ranges. The [top-ten concurrency report](results/reference/20261217T200401Z/concurrency.md) covers 2, 4 and 8 clients. The [32K workload comparison](results/reference/20261217T200401Z/long-concurrency.md) measures the same profiles against both short raw continuations and the original chat workload. The December 13–14 concurrency audit remains separate.

The [three-launch concurrency report](results/reference/20261217T200401Z/repeatability.md) gives medians, ranges and overlap. The [greedy comparison](results/reference/20261217T200401Z/greedy.md) checks each shortlisted configuration against its own autoregressive target. Seven matched every completion. Both Crucible modes and Fast102 MTP gave repeatable differences. Fast102 changes both draft depth and continuation epochs between the two launches, so this comparison alone cannot isolate their effects.

The [five additional C8 profiles](results/reference/20261217T200401Z/quality-c8.md) cover Gufo Q8 and UD-Q8 DFlash2, Ciru CROWN DFlash2 and MTP, and CiruHalo Ultra MTP. Four fresh KL v2 captures reproduced the original target scores. Ultra reached 8/8 overlap on the short control and 1/8 on both other workloads across all three launches. Rebuild with `.venv/bin/python scripts/common/quality_c8.py results/reference/20261217T200401Z`.

The [five finalist trials](results/reference/20261217T200401Z/trials.md) compare engineering tasks, context cost with 2,048 generated tokens, five-minute C8 load and repeated prompts. Halogen led sustained throughput. All four Loom configurations reported hits for every repeated request at 16K and 64K. Halogen reported none under these settings. Its startup logs showed a 32K cache chunk, zero stores at 16K and 24 stores with KV pool evictions at 64K. These probes cannot establish behavior for other pool sizes or session policies. The first [UD-Q4 C1 launch](results/loom/20261218T185758.901737Z/run.json) lost its driver connection during 64K. The retry used the same settings.

To reproduce the trials, use the same profile settings as the linked launches and run each of `coding`, `scale1`, `scale8`, `soak`, `reuse` and `reuse64` separately through the Loom or Halogen benchmark launcher. Record run IDs by speed capture in `trial-runs.json` and run `.venv/bin/python scripts/common/trial_report.py results/reference/20261217T200401Z` to validate and rebuild the tables.

The [configuration review](ENGINE-CONFIGURATIONS.md) explains the builds and settings. The [supplement](results/reference/20261218T135743Z/report.md) completes the [remaining 38 profiles](next-wave.md). Together the two tables cover 75 configurations, with 70 v2 scores, three v1 top-five scores and two v1 top-20 scores. Brane lacks cache counters on both profiles. See [elapsed time](results/reference/20261218T135743Z/runtime.md) and [optimization options](results/reference/20261218T135743Z/optimizations.md). [Patched Gufo DFlash2](results/snailgufo/20261218T002907.634394Z/run.json) failed during startup and has no rank.

Read the [benchmark report](results/audit-20261213/REPORT.md) and [release follow-up](results/audit-20261213/UPDATE.md) for the December 2026 measurements.
