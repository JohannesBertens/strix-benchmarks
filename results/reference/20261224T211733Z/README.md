# December 25 quality results

**Stopped before completion.** All three capped baselines and Qwen4 low with full context finished. NemoChonk low with full context stopped during IFEval with two requests outstanding. Muse-Glimmer low with full context and Tool Eval Bench never started. These results are archived on GitHub only. The [separate xhigh experiment](../20261224T152704Z/README.md) was also incomplete.

The capped baseline allowed 2,048 or 4,096 generated tokens by task. Full context removes those caps and the generation timeout. Engine limits still apply. The mean gives each benchmark equal weight.

| Configuration | Budget | Scored | Mean | Length finishes | Wall time |
|---|---|---:|---:|---:|---:|
| [Qwen4 · off](../../crucible/20261224T211733.676825Z/run.json) | Capped | 2,103 | 82.67% | 23 | 1:25:49 |
| [NemoChonk · low](../../nemochonk/loom-q4/20261224T224333.526982Z/run.json) | Capped | 2,103 | 86.12% | 118 | 3:13:44 |
| [Muse-Glimmer · low](../../muse-glimmer-1.5/libosmos/20261225T015728.847926Z/run.json) | Capped | 2,103 | 88.72% | 24 | 3:06:24 |
| [Qwen4 · low](../../crucible/20261225T050404.116517Z/run.json) | Full context | 2,103 | 88.24% | 0 | 10:11:59 |
| [NemoChonk · low](../../nemochonk/loom-q4/20261225T151614.448334Z/run.json) | Full context | 54 | Incomplete | 0 | 5:21:02 |

## Accuracy by task

| Test | Qwen4 capped | NemoChonk capped | Muse-Glimmer capped | Qwen4 full context | Qwen4 change |
|---|---:|---:|---:|---:|---:|
| IFEval strict | 82.07% | 83.36% | 89.65% | 85.77% | +3.70 pp |
| HumanEval+ | 88.41% | 89.63% | 94.51% | 90.85% | +2.44 pp |
| GPQA Diamond | 73.23% | 79.29% | 80.81% | 85.86% | +12.63 pp |
| MATH-500 | 93.80% | 97.00% | 97.20% | 97.00% | +3.20 pp |
| MMLU-Pro subset | 75.86% | 81.29% | 81.43% | 81.71% | +5.86 pp |

NemoChonk full context scored 48/54 completed IFEval responses. The interrupted summary was last checkpointed at 50. The JSONL records contain the final count. No full-suite comparison is available for that configuration.

## Time and generated tokens per answer

| Configuration | Budget | Mean request | Median request | Mean tokens | Median tokens | Wall per scored answer |
|---|---|---:|---:|---:|---:|---:|
| Qwen4 · off | Capped | 4.83s | 3.59s | 456.0 | 349 | 2.45s |
| NemoChonk · low | Capped | 10.97s | 5.97s | 587.7 | 322 | 5.53s |
| Muse-Glimmer · low | Capped | 10.53s | 6.38s | 446.5 | 311 | 5.32s |
| Qwen4 · low | Full context | 34.23s | 4.58s | 3,353.0 | 424 | 17.46s |
| NemoChonk · low | Full context | 13.57s | 8.61s | 697.1 | 432.5 | 356.71s |

Request times include prompt processing and generation. Generated tokens include reasoning and exclude prompt tokens. Per-request figures only cover finished answers. Wall time includes startup, grading, overlap and work on unfinished requests. The two outstanding NemoChonk requests account for most of its elapsed time.

Qwen4 changed both reasoning and token limits. The low run averaged 3,010 reasoning tokens per answer. Twenty answers had reasoning closed by the engine to preserve space for a final answer. These returned without length cutoffs. Twenty-three answers exceeded 100,000 generated tokens.

Each completed task used three solo prompts followed by two client slots. The batching JSON in each completed capture reports overlap and rate estimates. The solo and paired prompts differ, so the ratio is approximate. See the [answer index](answers-at-stop.jsonl) and [method](../../../scripts/quality/README.md). Local raw responses and logs are excluded.
