# Qwen3.8-Flash-Next on Strix Halo

[Candidate selection and published comparisons](../../research/qwen3.8-flash-next.md) · [Pinned runtime and weight sources](profiles.py)

This suite covers stock Qwen3.8-Flash-Next text inference on a Ryzen AI Max+ 395 with 128 GB unified RAM. Each row represents a whole configuration. Differences in quantization and drafting affect throughput.

| Profile | Engine and pack | Drafting |
|---|---|---|
| crucible | 0.58.2 · EXL3 4.05bpw_h6_ng6 | MTP-7, stock model ID |
| halogen | 0.24.2 · HT43 and separate n-gram table | R2 HT4 draft head |
| gufo | 0.45.0 · Unsloth UD-Q4_K_XL | incoai DFlash2 Q4_K_M |

Run from the root using the repository Python environment on Linux. Install curl, rootless Podman with AMD GPU access, fuser and the native ROCm dependencies for Crucible. Allow at least 125 GiB on a local SSD for each installation. The setup script downloads the selected runtime, checks the release digest or pulls a pinned image, then verifies each checkpoint asset against the repository revision. Review the upstream licenses and [hardware notes](../../research/qwen3.8-flash-next.md) first.

```bash
profile=crucible
.venv/bin/python scripts/flash-next/measure.py "$profile" --plan
.venv/bin/python scripts/flash-next/setup.py "$profile"
.venv/bin/python scripts/flash-next/measure.py "$profile" --short
.venv/bin/python scripts/flash-next/measure.py "$profile"
```

Repeat with halogen and gufo. Default weights live under ~/models/qwen3.8-flash-next/PROFILE. Set MODELS to change the parent before setup and measurement. Run one profile at a time with the GPU and port 18088 idle. Inspect each short screen before continuing to 32K and 128K. Check the engine logs for the active drafter and run.json for memory pressure. Keep failed attempts and launch a fresh capture for retries.

The common streaming client sends the original Qwen prompts to the raw completions route, preserving the empty thinking block. The suite covers prose and code at 4K, 32K and 128K with three independent repeats. Each server receives one warm-up. Crucible uses nine launches, one per size and repeat, to prevent its paged KV pool from sharing prefixes across sizes. The standard schedule for the other engines uses one launch per repeat, with all six prompts per launch.

Crucible uses one stream, 196,608 context capacity, a 4,096-token prefill batch, the n-gram table on the host, a 2 GiB admission reserve and disabled vision, slot checkpoints, slot resume, host snapshots and prompt lookup. The server can keep GPU state briefly after the process exits, so the runner waits for GTT to return below 1 GiB between launches. The rejected shared-prefix captures are excluded from the comparison.

Use the actual input counts for timing. Zero reported cache reuse and all 128 generated tokens are required for every measured row. Prefill divides input tokens by time to first streamed text. Decode divides 127 by the elapsed time between first and last text. Each prompt shows the median and range across launches. The overall rate is the median of those six medians.

Evidence goes to results/qwen3.8-flash-next/PROFILE/UTC. Preserve the private launcher logs locally. From three full captures, generate the site input with the following command.

```bash
.venv/bin/python scripts/flash-next/export.py CRUCIBLE_RUN HALOGEN_RUN GUFO_RUN OUTPUT.json
```

The fourth pack is [FAF 2.3.1 with the stock Q6/Q4/Q8 weights](../alternatives/README.md). Its speed export lives at `results/qwen3.8-flash-next/faf/speed.json`. All previous speed exports retain their original paths and format.

## Concurrent requests

Use the repository Python environment and a free GPU. Run one engine at a time. The driver locks the benchmark workspace, checks port 18088, GPU users and utilization, and monitors memory. An unmapped or missing result on the site reads `na`. A slot count alone establishes no throughput.

```bash
.venv/bin/python scripts/flash-next/load.py faf control --plan
.venv/bin/python scripts/flash-next/series.py faf
.venv/bin/python scripts/flash-next/series.py halogen
.venv/bin/python scripts/flash-next/series.py crucible
.venv/bin/python scripts/flash-next/series.py gufo
.venv/bin/python scripts/flash-next/load_report.py /tmp/flash-next-load.json
```

| Workload argument | Site selection | Input and output | Offered clients | Launches |
|---|---|---|---|---|
| control | Short matched control | 3,182 in, exactly 512 out | 2, 4, 8 | 3 |
| 32k | Long | 32,768 in, exactly 2,048 out | 2, 4, 8 | 3 |
| chat | Original chat | Qwen-formatted raw prompts, up to 512 out | 2, 4, 8 | 3 |
| short | Independent clients | Same chat fixtures, up to 512 out | 2, 4, 8, 16 | 1 |

The shared Qwen4 client sends four C2 waves, two C4 waves and one C8 wave. Independent adds one C16 wave. Both matched workloads request a 36,864-token context per client. The chat and independent workloads request 8,192 to accommodate the FAF prefill chunk. The native four-agent replay requires a compatible streaming token client with per-agent state. HTTP waves do not supply those measurements.

For a failed phase, inspect the saved run.json, server.log and waves.jsonl. After resolving the issue use `series.py faf --workload control` with the corresponding engine and workload. The series driver waits for port release and skips complete launches. The individual load.py command always requests one new launch. Keep failed attempts. Some servers accept ignore_eos and still terminate early. The report rejects short continuations, known cache hits, incorrect prompt hashes and ambiguous sets of runs.

The report recomputes each launch using scripts/common/scores.py. Aggregate decode excludes one token per stream and spans first to last text per wave. End-to-end includes all tokens and request overhead. First-text time is the median request latency at that load. For each launch the overlap figure is the minimum across waves of the peak number of simultaneously decoding streams. The site shows launch medians and the individual overlap counts. Unreported cache counters remain unknown.

## KL v2

The Qwen4 BF16 scores cannot be reused. Use the Qwen3.8 teacher at revision `812d96e10a0dd82b69d749e68693698cf6c36daa`. The snapshot takes about 360 GB. The native F32 files need another 19 GB. The downloader validates file digests and can wait for disk space before requesting additional shards. Use the ROCm image and Transformers 5.27.1 overlay from [the reference setup](../reference/rocm.sh), and the CPU scoring environment in .cache/kld-env. The build helper uses the release source, clang and local ROCm libraries. On the measured host the SDK lacked headers, so it uses headers from the pinned ROCm image.

```bash
.venv/bin/python scripts/flash-next/reference_weights.py --wait
scripts/flash-next/build-logits.sh
id=$(date -u +%Y%m%dT%H%M%SZ)
scripts/flash-next/kld.sh teacher "$id"
scripts/flash-next/kld.sh faf "$id"
scripts/flash-next/kld.sh score "$id"
```

The two GPU phases may run in either order. The teacher checks that each complete window has the original token IDs. It streams one BF16 decoder layer at a time across the batch of right-padded windows. The n-gram lookup reads the corresponding rows from the 128 shards in concatenation order. Only causal prefixes before the original target positions contribute. The student uses the release dump_logits tool with the same n-gram table, YaRN factor, Q8 KV and precision options as the deployed FAF pack. Raw dumps stay under the ignored work directory. The shared native projector verifies the IDs and dimensions and scores the teacher's 200 selected IDs plus remaining probability mass. Publish only validated captures with all 10,240 positions across 20 windows. Keep other engines at `na` until their own native logits are available.

To audit an existing comparison, run `.venv/bin/python scripts/flash-next/verify_score.py "results/qwen3.8-flash-next/kld/$id"`. The command verifies both manifests, checksums and coverage, then reconstructs the score from the two raw captures. Publishing the scores does not require the binary dumps.

Crucible 0.58.2 rejects ignore_eos=true. The driver omits that option on 0.58.2. Crucible 0.63.0 uses ignore_eos on the fixed-length controls with cache bypass. Both versions require the full output length. GPU release and port release are checked separately between launches. A busy GPU is polled every five seconds for up to 15 minutes without stopping any service.

### Hy4.1 and Mistral native chat loads

Use the speed installations for WarpGrid FITQ 2.0, libosmos INT4, or either Mistral Loom pack. Run one installed pack at a time. The chat series uses three fresh launches through C8 and the independent series uses one through C16. These native chat runs request low effort and at most 512 output tokens. They share the prompt bodies with DeepSeek. The model's template determines the actual token counts. Raw matched continuations and native agent sessions remain separate.

```bash
.venv/bin/python scripts/flash-next/load.py fitq2 chat --plan
.venv/bin/python scripts/flash-next/series.py fitq2
.venv/bin/python scripts/flash-next/series.py hy-osmos
.venv/bin/python scripts/flash-next/load_report.py --family hy41 /tmp/hy-load.json
.venv/bin/python scripts/flash-next/series.py masterclass
.venv/bin/python scripts/flash-next/series.py crown
.venv/bin/python scripts/flash-next/load_report.py --family mistral-5-flash /tmp/mistral-load.json
```

WarpGrid keeps four 262,144-token slots. libosmos uses four 32,768-token slots for these waves. Both Mistral packs keep the single-row 196,608-token allocation used for speed. Client counts measure offered load. Read the minimum peak overlap in each launch before interpreting queueing as parallel decoding. Reports require the full series and reject any reported prompt reuse. Run `scripts/flash-next/smoke_deepseek.py` with the project Python to exercise the loopback protocol without reserving the GPU.
