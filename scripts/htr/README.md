# DeepSeek V4.1 Flash 1214 on HTR-Loom-Serve-DeepSeek

For the [December 31 dashboard snapshot](../../results/reference/20261231T131314Z/runs.json), use the [0.0.7 override](#htr-007-comparison). HTR used one launch per concurrency workload with four slots. Report actual overlap alongside the offered client count. Intentional prefix-cache and vision tests are separate from cold speed. No matching HTR KLD capture is available.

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

## DeepSeek concurrent speed follow-up

Use the existing HTR and [Loom target-only](../alternatives/README.md) packs with the shared [wave protocol](../flash-next/README.md#concurrent-requests). Restore one pack at a time to the local SSD and check the GPU and port before starting. The original single-client results remain the baselines. Both packs have the same tokenizer. The driver validates its SHA-256 before building matched continuations.

```bash
.venv/bin/python scripts/flash-next/load.py htr-155 control --plan
.venv/bin/python scripts/flash-next/series.py htr-155
# After restoring the Loom pack
scripts/alternatives/prepare-loom.sh waves
.venv/bin/python scripts/flash-next/load.py ds-loom chat --plan
.venv/bin/python scripts/flash-next/series.py ds-loom
.venv/bin/python scripts/flash-next/load_report.py --deepseek /tmp/deepseek-load.json
```

HTR keeps exact prefill, Engram and DSpark-5 with four 36,864-token slots. Loom uses a separate four-row package with a shared pool of 147,456 tokens, target-only decoding and no prefix cache. The existing one-row build remains available. These allocations limit memory use on 128 GB. C8 and C16 measure offered load including queueing. Inspect each launch's minimum peak stream overlap before interpreting throughput.

Run three launches per matched workload and three for original chat. Independent uses one launch through 16 clients. Original chat and independent use the native chat API with low reasoning and the shared prompt bodies. For the matched control and long runs, the raw API must report exactly 3,182/512 and 32,768/2,048 input/output tokens respectively. The 900-second socket timeout allows for queued prefills. A missing API, early termination or invalid count leaves the corresponding series unavailable. The report validates prompt hashes, overlap, timing scores and cache reporting. It skips incomplete series. Inspect failed captures before retrying only the affected workload with `series.py PROFILE --workload WORKLOAD`. The output is speed evidence only.

On the installed Loom 0.3.0 build, the raw completions route returns HTTP 404. The default series for ds-loom therefore runs native chat and independent loads only. HTR reports one extra input token on the raw route. Trim one source token at the start of each excerpt, preserving its continuation point, and verify exact counts against server usage. Both workloads still require all requested output tokens. After a launch the driver waits up to 15 minutes for GPU users to exit and utilization to fall to 5% or below.

### Memory stops

For DeepSeek Loom, a C8 memory stop is recorded as `OOM` only when the memory guard reports killing the matching server below its hard limit and the final wave has a failed C8 request. The launch stays failed. Complete C2 and C4 waves remain eligible for scoring. If any required launch hit this limit, the C8 cell displays OOM across all metrics and no C8 median is calculated. An unattempted C16 stays `na`. The details identify how many launches stopped. Other stream failures do not establish OOM.

The runner writes a sanitized `waves/oom.json` and the lower-load scores. To process existing runs with local logs, use `.venv/bin/python scripts/flash-next/oom.py RUN_DIRECTORY` before rebuilding the report. Raw server and memory guard logs remain local.

After increasing available memory, retry only the missing launches. The series driver counts a confirmed Loom memory stop as an attempted launch, so use the individual driver once per failed launch. For example, if one chat launch and the independent sweep stopped at C8, run these after restoring the four-row package.

```bash
.venv/bin/python scripts/flash-next/load.py ds-loom chat
.venv/bin/python scripts/flash-next/load.py ds-loom short
.venv/bin/python scripts/flash-next/load_report.py --deepseek /tmp/deepseek-retry.json
```

The report selects complete captures first and fills any remaining places with the most recent confirmed memory stops. Earlier failed captures stay on disk. Check the selected run IDs and report any change in host configuration between repeats.

### December 30 memory retries

The [recomputed table](../../results/deepseek-1214/load.json) includes a third successful HTR 32K launch and a third successful Loom chat launch. Each series combines two earlier launches with one on the 116 GiB GTT and 512 MiB UMA configuration. The benchmarks kept their existing four-row engine settings. Overlap counts client streams between first and last text, including interleaved processing.

The first new [independent Loom attempt](../../results/deepseek-1214/ds-loom/20261230T130432.666636Z/waves/waves.jsonl) received partial text but no final token counts at C16. The memory guard recorded no stop. That launch is excluded from all medians. The [complete retry](../../results/deepseek-1214/ds-loom/20261230T131653.069704Z/waves/scores.jsonl) includes 16 overlapping streams and 8,192 output tokens at C16. Earlier memory stops remain archived. The raw prompt workloads on Loom are still unavailable.

### HTR 0.0.7 comparison

The default remains 0.0.6 for historical runs. Select the new runtime for all steps in one shell, keeping the 1.55 bpw pack local. The vision smoke test uses Fedora Calculator and Chess icons and records their hashes, first visible text times and usage. Its chat server uses a 1 GiB RAM prefix cache, on-demand vision and no disk KV. All cold timings keep cache reuse disabled.

```bash
export HTR_VERSION=0.0.7
scripts/htr/setup.sh
.venv/bin/python scripts/htr/measure.py --short
.venv/bin/python scripts/htr/measure.py
# Set HTR_SPEED_RUN to the UTC directory name printed by the full run.
export HTR_SPEED_RUN=20261230T202056.227836Z  # example from this comparison
.venv/bin/python scripts/common/vision_probe.py htr
for workload in short control chat 32k; do
  .venv/bin/python scripts/flash-next/load.py htr-155 "$workload"
done
```

Each load command measures one launch and checks that the binary matches the selected speed capture. Use the actual observed overlap and keep these individual runs separate from the published three-launch comparisons.

For the longer multimodal cache control, run `.venv/bin/python scripts/common/vision_probe.py htr --long-images` once for each HTR_VERSION. An identical text block follows each image so that a changed image must invalidate the preceding cached content. Compare both response text and cached token counts.
