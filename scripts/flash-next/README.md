# Qwen3.8-Flash-Next on Strix Halo

[Candidate selection and published comparisons](../../research/qwen3.8-flash-next.md) · [Pinned runtime and weight sources](profiles.py)

This single-user test covers stock Qwen3.8-Flash-Next text inference on a Ryzen AI Max+ 395 with 128 GB unified RAM. Each row represents a whole configuration. Differences in quantization and drafting affect throughput.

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

KLD is outside this speed suite.
