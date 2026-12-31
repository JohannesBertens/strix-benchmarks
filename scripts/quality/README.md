# Local model quality evaluation

[Research and timing assumptions](../../research/README.md). Run from the project root on Linux with uv, curl, fuser, rootless Podman, the [Crucible 0.45.1 DFlash2 profile](../../results/reference/20261217T200401Z/report.md) in .cache/crucible-v0.45.1 and the weights expected by scripts/crucible/start.sh. That version reproduces the original task runs. Newer speed rankings do not change the recorded task settings. Setup downloads pinned data and Google's IFEval grader into .cache/quality, validates SHA256 and builds a Python sandbox.

```bash
scripts/quality/setup.sh
.cache/quality/env/bin/python scripts/quality/run.py --check
# Only with permission to reserve an idle GPU
.cache/quality/env/bin/python scripts/quality/run.py
```

The check uses CPU and Podman only. The run takes results/.lock and checks port 18088, card0 activity and /dev/kfd. It reuses the shared managed speed launch for its single slot and stops only that server. Allow several hours. Use a persistent terminal. For a failed run, inspect run.json, quality/server.log and the last local response, then supply `--retry results/crucible/<failed-UTC>`. A new capture reuses the scored prefix for unchanged inputs. Retry only with unchanged grading. For a new protocol start fresh.

## Choosing comparable scores

Use the [bounded three-model protocol](#recommended-three-model-run-with-bounded-low-reasoning) for full task runs and the [matched 250-question screen](#matched-250-question-screen) for light comparisons. Keep a record of model, quantization, build, reasoning, caps, prompt ID and grading version for each answer. Reuse an answer only under matching settings. Report truncations, failures and coverage. The [stopped and maximum-effort experiments](#maximum-reasoning-and-targeted-retries) remain excluded from published task rankings.

[Tool Eval Bench with Hard Mode](#tool-eval-bench-with-hard-mode) has its own limits and scoring. The [December release data](../../results/reference/20261230T201942Z/release.json) updates Muse tool use on libosmos 0.39.1. It does not replace the five-task capture. Keep tool scores in the existing Quality visualization and show engine and quant in the mean accuracy table. A speed or target-KLD refresh alone cannot update task accuracy.

## Recommended three-model run with bounded low reasoning

From the repository root, preview the estimate with Python 3. For execution,
install the three speed profiles described below and run `scripts/quality/setup.sh`
to prepare both Python environments. Use an authorized idle GPU.

```bash
scripts/quality/bounded.sh --plan
scripts/quality/bounded.sh --run
# After a failure, inspect the capture and use the batch path printed at startup
scripts/quality/bounded.sh --resume .cache/quality/BATCH
```

Run Qwen4, NemoChonk Loom UD-Q4_K_XL and Muse-Glimmer libosmos sequentially.
Each model gets 2,103 questions followed by Tool Eval Bench 3.3.0 on a fresh
server. Use low effort with thinking enabled, temperature zero and two clients.
Each of the five tasks begins with three single-client samples for the batching
comparison. Generation limits include reasoning and final output.

| Task | Cases per model | Generated tokens per answer |
|---|---:|---:|
| IFEval | 541 | 4,096 |
| HumanEval+ | 164 | 4,096 |
| GPQA Diamond | 198 | 16,384 |
| MATH-500 | 500 | 8,192 |
| MMLU-Pro subset | 700 | 8,192 |
| Tool Eval standard | 69 | 2,048 per turn |
| Tool Eval Hard Mode | 40 | 4,096 per turn |

The five tasks use a 600-second HTTP timeout. Tool requests use a 180-second
HTTP inactivity timeout. Tool scenarios retain their own turn limits, eight
by default and up to 16 with overrides. Report tool scores separately and
check infrastructure failures before comparing models.

Resume skips completed captures, reuses validated answers from a failed
quality phase and restarts a failed tool phase in a new capture. Find the
comparison in `results/reference/BATCH/` with `quality.md`, `tools.md`,
their JSON counterparts and `answers.jsonl` for answer provenance.

The preview uses measured two-client task durations and token counts from
the December captures. It clips Qwen4's low outputs and assumes previously
truncated answers consume half the extra allowance for the central estimate.
The short and long cases use zero and all of the extra allowance. Tool timing
is unmeasured. Budget three turns of 400 tokens each at 75% of observed
throughput, varying from two turns of 200 to five of 800. Allow two minutes
per model for startup and transitions. These estimates exclude setup and retries.

To inspect optional retries for a completed bounded quality capture, replace
RESULTS_RUN with its directory and select the corresponding profile.

```bash
.cache/quality/env/bin/python scripts/quality/run.py --profile qwen4 --jobs 2 --retry-length RESULTS_RUN --plan
```

Remove `--plan` to rerun only answers ending in `length` at twice the task
limit. This creates a separate diagnostic capture and preserves the original
grades. Tool scenarios are excluded from this retry.

## Original single-client protocol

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

## Maximum reasoning and targeted retries

**Incomplete and excluded from the Quality tab.** The [December 24 Qwen4 xhigh experiment](../../results/reference/20261224T152704Z/README.md) stopped after 244 distinct answers. The repository retains both partial captures for audit and reuse. Neither other model started at maximum effort. The dashboard requires complete, comparable runs.

Run `scripts/quality/max-thinking.sh` with an idle, authorized GPU. This uses all
five tests and selects each model's incorrect **or** length-limited answers
from the December 23 baseline. The union includes 410 Qwen4, 285 NemoChonk
and 249 Muse-Glimmer answers. The script runs one server at a time. Qwen4 uses
xhigh, NemoChonk max and Muse-Glimmer xhigh. The prompts, temperature,
graders and HumanEval+ sandbox limits stay fixed.

There is no per-task generation cap or completion timeout in this mode.
Crucible tokenizes the formatted prompt and uses the remaining 262,144
positions, including its final predicted token. Loom counts chat input
against 1,048,576 positions. libosmos uses the remaining 262,144-token context
when the request omits max_tokens. Generation can still hit a context limit.
The report counts length finishes. Only the final answer is graded.

For one profile run
`.cache/quality/env/bin/python scripts/quality/run.py --profile qwen4 --max-thinking --misses --jobs 2`.
Add `--plan` for counts only. Add `--retry FAILED_RUN` for an interrupted
run. QWEN_RETRY supplies the first failed capture to the batch script.
The existing --short option restricts the suite to IFEval, HumanEval+
and GPQA Diamond. The batch script leaves all five enabled.

### Timing and score interpretation

The driver calibrates with three distinct single-client prompts for tasks
with at least 20 outstanding retries. It then continuously refills two
client slots. Grading runs on the main thread. Each row records actual
request times and offered concurrency. Reused serial answers have no timing
interval. To inspect completion counts and throughput during a run use
`python3 scripts/quality/report.py RUN` and
`python3 scripts/quality/batching.py RUN`. The latter measures completed
requests only. Client overlap does not establish simultaneous GPU execution.
The estimated throughput ratio uses single-client rates for the same tasks
and different questions. Long reasoning traces can strongly affect it.

The batch writes quality-delta.md, quality-delta.json and max-answers.jsonl
to results/reference/<batch-UTC>/. The comparison pairs IDs and prompt hashes.
Hybrid accuracy replaces all selected answers, including previously correct
truncations. It carries forward all other baseline grades. This deliberately
selective retry cannot estimate maximum-effort accuracy across all prompts.
A full comparison also changes effort, output limits and concurrency together.

### Reuse without regenerating answers

Keep the original run folders including ignored quality/work/ responses.
Each maximum-effort row links to its original response and SHA256. The index
includes the original profile, model, options, effort, context, concurrency,
test, question ID, prompt hash, outcome and token usage. For the original
Qwen4 baseline the index restores the launch settings from the original runner.
Build an additional index using `python3 scripts/quality/ledger.py OUTPUT RUN ...`.
Include interrupted runs too, so completed answers outside the selected subset
can be used later. The index deduplicates by original response path.

Use `scripts/quality/resume-max.sh results/reference/BATCH/max-answers.jsonl`
to check remaining counts without inference. Append `--run` to fill the gaps
when authorized. To resume just one model use --max-thinking --jobs 2 and
repeat `--reuse RUN` for every compatible source directory. The loader checks
the model, engine, fixture, prompt and saved response hashes, rejects
conflicting duplicates and issues requests only for missing IDs. Reuse
accepts complete or interrupted captures after the source process exits.

## Fresh baseline and low reasoning

Run `scripts/quality/baseline-low.sh` to generate six full captures. The first
three use the original generation caps with Qwen4 off and the other models
on low. The next three use `--low-unlimited` for all models, with no request
timeout or per-task token budget. Physical context limits and native answer
reservations still apply. The model order is Qwen4, NemoChonk, Muse-Glimmer
in both rounds. Each test starts with three single-client prompts for rate
calibration, then uses two client slots. Every prompt runs once per round.
HumanEval+ retains its independent sandbox limits for executing generated code.

Pass the original .cache/quality/<batch-UTC> directory as the sole argument
to resume after a failed capture. The driver skips completed captures and
checks the failed capture before reusing scored IDs. Raw responses remain in
the original work directories. The two rounds never reuse each other's answers.

The final results/reference/<batch-UTC>/ directory contains baseline-low.md,
baseline-low.json and answers.jsonl. Rebuild with
`python3 scripts/quality/paired.py BASE_QWEN BASE_NEMO BASE_MUSE LOW_QWEN LOW_NEMO LOW_MUSE NEW_DESTINATION`.
The analysis checks all response hashes, summary counts, prompt alignment,
effort and token budgets. Qwen4 changes both effort and budget, while the
other two models change only the budget. Batching speed estimates use
different prompts for calibration and concurrent generation.

## Tool Eval Bench with Hard Mode

[Tool use research](../../research/tool-eval-bench.md). Run setup.sh to
install Tool Eval Bench 3.3.0 in an isolated Python 3.12 environment. After
the baseline-low.sh batch finishes, run
`scripts/quality/tools.sh .cache/quality/BATCH` with that batch's directory.
Use the same argument to resume. Completed tool captures are skipped, and
a failed tool phase starts again in a new directory. No raw text, headers,
server metadata or credentials from the library's report belong in Git.
The local work directory retains the full report and scenario traces.

The driver starts a fresh server for each matched configuration, with the
same reasoning options as the corresponding quality run. It calls the pinned
Python API on the local OpenAI chat endpoint, with simulated tools only,
no external judge, no engine probe, seed 42, temperature zero, two clients,
one trial, fixed reference date 2026-03-20 and the original scenario turn
limits (eight by default, with scenario overrides). Standard TC-01 through
TC-69 and Hard Mode TC-70 through TC-109 run together.

The baseline uses the package's per-turn defaults (4,096 tokens with
thinking off or 16,384 with thinking enabled) and a 600-second HTTP timeout.
For the older unlimited low run, a local adapter removes the HTTP timeout and replaces
per-turn caps with remaining context. The ungraded warmup is unchanged.
Scenario turn limits still prevent endless tool loops. The harness writes
one tools/scenarios.jsonl per capture and tools.json plus tools.md in the
batch report directory. Infrastructure failures are excluded by the official
grader. Check graded counts and the safety rating before comparing scores.
Tool scores are separate from the five-task mean.

## Flash tool-use comparison

Use the single-request decode leader in each published speed comparison. Prepare
the [Mistral](../flash/README.md), [Qwen3.8](../flash-next/README.md) and
[Hy4.1](../hy41/README.md) weights and runtimes first. Restore archived weights
to the SSD. Use the Tool Eval environment installed by setup.sh. From the root,
run these separately on an idle GPU. Capture paths print on the first line.

```bash
python=.cache/quality/teb/bin/python
"$python" scripts/quality/flash_tools.py masterclass
"$python" scripts/quality/flash_tools.py halogen
"$python" scripts/quality/flash_tools.py fitq2
"$python" scripts/quality/tool_report.py --flash MASTERCLASS_RUN HALOGEN_RUN FITQ2_RUN results/reference/BATCH
```

All three use one client because the measured Loom card has one row.
The standard 69 scenarios allow 2,048 tokens per turn and the 40 Hard Mode
scenarios allow 4,096. Use temperature zero, seed 42, mock tools, a 180-second
inactivity timeout and scenario-specific turn limits. MASTERCLASS and Halogen
request low effort. WarpGrid v0.12.0 renders Hy4.1 reasoning as high or off, so
use high with the same per-turn caps. The WarpGrid speed-only prefix override
is disabled during tool use. The scores compare these deployed configurations
with different reasoning policies. They do not measure throughput or contribute
to the five-task accuracy mean. Publish run.json, tools/scenarios.jsonl and
tools/summary.json only. Keep traces in tools/work local.

Loom can serve health checks during weight loading. The Flash tool runner
waits for one unscored 16-token chat request before starting Tool Eval on
Loom. Its 1,800-second startup timeout applies only to readiness. The first
attempt timed out before the first two scenarios received a response. That
interrupted capture is excluded. The replacement run starts from TC-01.

## Flash five-task suite

Use the same installed fixtures, sandbox and weight preparation as above.
The drivers read the three published speed comparisons and check that each
selected profile still leads its family on decode. Run from the project root.

```bash
.cache/quality/env/bin/python scripts/quality/run.py --check
scripts/quality/flash.sh --plan
scripts/quality/flash.sh --run
# Resume the batch directory printed on the first line after a failed phase.
scripts/quality/flash.sh --resume .cache/quality/BATCH
```

| Order | Profile | Runtime | Reasoning | Clients |
|---|---|---|---|---:|
| 1 | halogen | Qwen3.8 Flash-Next HT43 | low | 1 |
| 2 | fitq2 | Hy4.1 Flash WarpGrid FITQ 2.0 | high | 2 |
| 3 | masterclass | Mistral 5 Flash Loom MASTERCLASS | low | 1 |

The order is sequential. Halogen has one KV slot and Loom uses a single
row. WarpGrid uses two clients after three serial samples per task. Check
`quality/batching.json` for actual client overlap. Hy4.1 supports high or
disabled reasoning. The other models use low, matching the tool comparison.
Loom waits for one ungraded readiness request and its private card permits
the full 16,384-token GPQA budget.

The 2,103 prompts per model use the bounded token limits above and temperature
zero. Graded rows record the response digest, settings, original capture,
token usage and finish reason. Leave the local work directories in place for
recovery. A failed phase can reuse verified answers. The report checks
the prompt IDs and hashes against the earlier bounded suite, then writes
`quality.md`, `quality.json` and `answers.jsonl` under `results/reference/BATCH/`.
Publish only sanitized run metadata, scores, summaries and the response index.

### Matched 250-question screen

The [sampling study](../../research/quality-light.md) defines a fixed subset
of the full suite. Create a mixed batch from the project root as follows.

```bash
work=.cache/quality/$(date -u +%Y%m%dT%H%M%SZ)
mkdir "$work"
touch "$work/flash" "$work/light-fitq2" "$work/light-masterclass"
scripts/quality/flash.sh --resume "$work"
```

Each `light-PROFILE` marker selects the 250-prompt screen for that profile.
Set the markers before launching that profile and leave them in place when
resuming. Halogen runs all 2,103 prompts in this example. The report uses only
its matching 250 responses for the three-way comparison. `sample.json` records
the selected IDs. The source summaries and answer index retain all graded
answers. To complete a light capture later, run the same bounded profile
without `--light` and pass `--reuse PATH_TO_CAPTURE`. The reuse check reads
the original responses, so keep the ignored work directories.

For the light suite the GPQA HTTP timeout is 1,200 seconds. A two-client
WarpGrid request can take over 600 seconds to reach the original 16,384-token
cap. Other quality tasks retain the 600-second timeout. The cap and grader
are unchanged. After a timeout, retry checks the selection hash and settings
before scoring any saved but ungraded response. The original timing of such
a response is unavailable. It contributes to accuracy and token counts in
the answer index and is excluded from active-time and overlap calculations.

For a mixed screen, the report also rescores the three December 25 bounded
captures on the same IDs. The `runs` array covers the matched sample.
`full_runs` contains only new captures that completed all 2,103 prompts.
The original summaries retain full-capture totals and timings.

### Complete a light Flash capture

Use `scripts/quality/complete-flash.sh CAPTURE --plan` to validate the original responses and count remaining IDs. Use `--run` with the same path to complete the suite. The input is the directory containing the original run.json. Keep the local response files. For a retry, pass the failed expansion directory. The script rechecks the light source and the answers saved in the failed expansion, rejecting conflicts.

The bounded limits, temperature and reasoning settings remain fixed. WarpGrid uses two clients and high effort. Mistral MASTERCLASS and DeepSeek HTR each use one client and low effort. The GPQA socket timeout remains 1,200 seconds. The five tasks expand from 250 to 2,103 responses. Each completed capture produces its own validated report and response index in results/reference. The original light report and separate Tool Eval runs remain unchanged.
