# Local model quality on Strix Halo

Each configuration answered the same 2,103 prompts once at temperature zero. The table shows correct answers and accuracy. Bold marks the highest observed score on each test.

| Benchmark | Qwen4 | NemoChonk | Muse-Glimmer |
|---|---:|---:|---:|
| IFEval strict | 429/541 (79.30%) | 457/541 (84.47%) | **485/541 (89.65%)** |
| HumanEval+ | 146/164 (89.02%) | 150/164 (91.46%) | **156/164 (95.12%)** |
| GPQA Diamond | 131/198 (66.16%) | 157/198 (79.29%) | **160/198 (80.81%)** |
| MATH-500 | 469/500 (93.80%) | 485/500 (97.00%) | **486/500 (97.20%)** |
| MMLU-Pro subset | 523/700 (74.71%) | **572/700 (81.71%)** | 570/700 (81.43%) |
| Equal-weight mean | 80.60% | 86.79% | 88.84% |
| Total correct | 1698 | 1821 | 1857 |
| Truncated | 23 | 113 | 24 |
| Wall time | 1:50:27 | 4:15:48 | 5:43:30 |

## Run evidence

- [Qwen4](../../crucible/20261223T135334.648393Z/quality/summary.json) · Qwen4-35B-A3B EXL3 4.0bpw · crucible 0.45.1 · dflash2
- [NemoChonk](../../nemochonk/loom-q4/20261223T160327.390498Z/quality/summary.json) · mistralai/NemoChonk-Nano-95B-A7B-Preview UD-Q4_K_XL · loom 0.3.0 · mtp
- [Muse-Glimmer](../../muse-glimmer-1.5/libosmos/20261223T201926.765550Z/quality/summary.json) · meta-models/Muse-Glimmer-1.5-30B INT4-Q4_K · libosmos 0.34.3 · dflash2

## Interpretation

Qwen4 requested thinking off. NemoChonk and Muse-Glimmer both used their lowest reasoning effort (low). The same token caps include reasoning. Truncated answers remain in the denominator. The comparison includes model, quantization, template and engine differences.

IFEval uses strict prompt compliance. MMLU-Pro includes 50 fixed questions from each of 14 subjects. The mean gives each benchmark equal weight. Total correct gives each question equal weight. Wall time includes startup and grading. All requests were serial. No KLD measurements were taken.

## Truncated answers

| Benchmark | Qwen4 | NemoChonk | Muse-Glimmer |
|---|---:|---:|---:|
| IFEval strict | 9 | 44 | 13 |
| HumanEval+ | 0 | 3 | 1 |
| GPQA Diamond | 2 | 25 | 1 |
| MATH-500 | 5 | 7 | 3 |
| MMLU-Pro subset | 7 | 34 | 6 |
