# Qwen4 quality evaluation

[Research and timing assumptions](../../research/README.md). Run from the project root on Linux with uv, curl, fuser, rootless Podman, the [Crucible 0.45.1 DFlash2 profile](../../results/reference/20261217T200401Z/report.md) in .cache/crucible-v0.45.1 and the weights expected by scripts/crucible/start.sh. This is the single-request speed leader in the full matrix. Setup downloads pinned data and Google's IFEval grader into .cache/quality, validates SHA256 and builds a Python sandbox.

```bash
scripts/quality/setup.sh
.cache/quality/env/bin/python scripts/quality/run.py --check
# Only with permission to reserve an idle GPU
.cache/quality/env/bin/python scripts/quality/run.py
```

The check uses CPU and Podman only. The run takes results/.lock and checks port 18088, card0 activity and /dev/kfd. It reuses the shared managed speed launch for its single slot and stops only that server. Allow several hours. Use a persistent terminal. For a failed run, inspect run.json, quality/server.log and the last local response, then supply `--retry results/crucible/<failed-UTC>`. A new capture reuses the scored prefix for unchanged inputs. Retry only with unchanged grading. For a new protocol start fresh.

## Protocol

One zero-shot greedy chat request per item, temperature zero, spec 7, thinking disabled by request, one slot. See run.py for exact prompts. This local regression protocol differs from vendor few-shot and repeated sampling results. Actual token use can differ from the research estimates.

| Phase | Cases | Max new tokens | Scoring |
|---|---:|---:|---|
| IFEval | 541 | 2048 | Google strict prompt accuracy, also loose and instruction rates |
| HumanEval+ | 164 | 2048 | One Python implementation, EvalPlus expanded test function, pass@1 |
| GPQA Diamond | 198 | 4096 | Authors' archive, options shuffled with Python seed 42, final letter |
| MATH-500 | 500 | 4096 | Math-Verify extraction and equivalence against boxed reference |
| MMLU-Pro | 700 | 2048 | First 50 per subject by ascending SHA256 of strix-v1/ followed by question ID, final letter |

HumanEval+ runs each response with no host mounts, network or capabilities in a read-only non-root container with 1 GiB memory, 32 processes, 6 CPU seconds soft limit and 12 seconds wall limit. A timeout counts as a failure. This uses the distributed tests with local code extraction and limits. Choice answers require a final letter or Answer line. Missing parses count as incorrect. Truncations remain in the denominator and are flagged.

## Evidence

Each new results/crucible/<UTC>/run.json records status. The sibling phase directory quality/ follows the same layout as speed/ without modifying older captures. Check summary.json after item one, every 25 items and at each phase end. Only a complete run.json represents all 2,103 questions. JSONL rows contain IDs, prompt hashes, correctness, usage, finish reasons and elapsed seconds including grading. Raw responses in quality/work/ and server.log are local. Review metadata before publishing. Do not commit results in a PR. This run measures serial task accuracy only, with no concurrent waves or KLD capture.

For a live table run `python3 scripts/quality/report.py results/crucible/<UTC>`. Add `--wait` to wait for completion, verify the expected counts, unique IDs and summary against the JSONL records and write quality/report.md. A failed run exits without a final report.

## Three-model comparison

Run `scripts/quality/pair.sh` from the root with an idle reserved GPU. It uses the existing completed Qwen4 capture 20261223T135334.648393Z, then runs [NemoChonk Loom UD-Q4_K_XL](../nemochonk/README.md) with MTP followed by [Muse-Glimmer 1.5 libosmos INT4-Q4_K](../muse/README.md) with DFlash2. Install both speed profiles first. Each server shuts down before the next launches. Only one request is outstanding even when the server supports more. A failed phase stops the sequence.

Each capture has its own quality/ under results/nemochonk/loom-q4/ or results/muse-glimmer-1.5/libosmos/ and its UTC timestamp. Use `--profile nemochonk` or `--profile muse` with run.py to run individually or retry the matching profile. The default profile remains qwen4. The profiles share prompts, grading, temperature and token budgets. Both use low reasoning effort. Loom's NemoChonk template maps none and minimal to low. The quality runner overrides Muse's high speed-test default with low (strength 8). Only final answer content is graded. Thinking consumes the generation budget.

The pair script writes results/reference/<batch-UTC>/quality.md after validating both captures against Qwen4. To rebuild in a new directory, run `python3 scripts/quality/compare.py QWEN_RUN NEMO_RUN MUSE_RUN DESTINATION`. The inputs are run directories containing run.json. Verification checks completion, item IDs, prompt hashes, dataset manifest, generation limits, counts and recalculated summaries. Per-task percentages and the equal-weight mean describe the configurations, including their different reasoning settings.

The comparison also writes quality.json for the dashboard. It contains each task count, correct totals, elapsed time, truncations and links to the source summaries. Only completed runs with matching IDs and prompt hashes are accepted.
