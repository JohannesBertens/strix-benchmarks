# DeepSeek V4.1 Flash 1214 on HTR-Loom-Serve-DeepSeek

The [1.55 bpw HTR weights](https://huggingface.co/hstolte/DeepSeek-V4.1-Flash-1214-HTR-1.55BPW/tree/ff555c9b8d3b523340a3944e177021de6d183d67) require the [gfx1151 runtime](https://github.com/HawgAuto/HTR-Loom-Serve-DeepSeek/releases/tag/v0.0.6). See the [machine and storage checks](../../research/deepseek-v4.1-flash-1214-strix.md). Use a local NVMe drive with at least 220 GiB free for weights and Engram. Keep any desired disk reserve in addition. Use the repository root and its Python environment. The setup checks the archive SHA-256 and the included file checksums. Download verifies every file against the pinned model revision.

```bash
scripts/htr/setup.sh
.venv/bin/python scripts/htr/measure.py --download
.venv/bin/python scripts/htr/measure.py --plan
.venv/bin/python scripts/htr/measure.py --short
.venv/bin/python scripts/htr/measure.py
.venv/bin/python scripts/htr/export.py FULL_RUN OUTPUT.json
```

The runner checks GPU and port 18088 availability. It starts a single loopback slot with 32,768 context for the screen and 196,608 for the full suite. Enable DSpark-5 and Engram with a 1,024 MiB row cache. Verify both at server readiness. Disable RAM and disk prefix reuse and set `DSV41_CED_TAIL=0` for full prefill across all 40 layers. The standard runtime uses an approximate prefill path. Use 2,048-token prefill chunks and temperature zero.

The screen uses one launch and the smallest two cases. The full run uses three independent launches, each with a 16-token warm-up and all six fixed prose and code bodies via the chat API. Count actual prompt tokens from the server. Each measured request must report 128 output tokens and zero cached input tokens. Measure input tokens divided by time to first streamed text and 127 tokens divided by first-to-last text time. Use the median per case followed by the median of those six values. These are single-client measurements. No concurrent requests or KLD scores are included.

## Light quality and Tool Eval Bench

Export the full speed run to `results/deepseek-1214/speed.json`. Set up both [quality environments](../quality/README.md) first. From the project root run the following commands in order.

```bash
scripts/quality/htr.sh --plan
scripts/quality/htr.sh --run
```

The runner verifies the speed capture and runtime hash. It uses that same context, one client, temperature zero and low reasoning. Each server gets an unscored readiness request. The [fixed 250 prompts](../../research/quality-light.md) run first. Tool Eval Bench 3.3.0 follows with 69 standard scenarios and 40 Hard Mode scenarios, capped at 2,048 and 4,096 tokens per turn respectively. These are separate scores. Check graded coverage and exclusions before comparing models.

The first line identifies the batch directory. Use `scripts/quality/htr.sh --resume .cache/quality/BATCH` after diagnosing a failed phase. It skips completed captures, reuses saved light answers and restarts a failed tool suite in a new capture. Reports go to `results/reference/BATCH/`. Keep raw responses and launcher logs local.
