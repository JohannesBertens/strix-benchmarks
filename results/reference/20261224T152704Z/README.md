# Incomplete Qwen4 xhigh experiment

**Excluded from the dashboard’s Quality tab.** The experiment stopped on request before the planned evaluation finished. No complete xhigh score exists. The selected retries overrepresent earlier mistakes and cannot measure full-suite accuracy.

The [serial capture](../../crucible/20261224T152704.512649Z/run.json) graded 58 IFEval prompts. The [two-slot capture](../../crucible/20261224T160440.733117Z/run.json) targeted answers that were wrong or truncated in the December 23 baseline. It includes 12 eligible answers from the serial capture. Both run records retain their original interrupted status. The [answer index](max-answers.jsonl) deduplicates by source response and records 244 distinct graded answers.

| Retry task | Scored / selected | Correct on retries |
|---|---:|---:|
| IFEval strict | 116 / 116 | 70 |
| HumanEval+ | 18 / 18 | 10 |
| GPQA Diamond | 64 / 67 | 43 |
| MATH-500 | 0 / 32 | — |
| MMLU-Pro subset | 0 / 177 | — |

The 198 retry rows include the 12 reused responses. An additional 46 serial answers did not qualify for the retry set. Neither NemoChonk nor Muse-Glimmer started this experiment. Counts above come from the per-task JSONL files. Interrupted summary files show the last checkpoint and can lag the final saved row.

The [baseline index](baseline-answers.jsonl) identifies the original capped answers. Source paths and response hashes in both indexes identify local files. Raw text and runtime logs remain local. See the [reproduction and reuse instructions](../../../scripts/quality/README.md).
