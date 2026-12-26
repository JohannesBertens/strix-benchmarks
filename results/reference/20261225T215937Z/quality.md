# Local model quality on Strix Halo

Each configuration answered the same 2,103 prompts once at temperature zero. The table shows correct answers and accuracy. Bold marks the highest observed score on each test.

| Benchmark | Qwen4 | NemoChonk | Muse-Glimmer |
|---|---:|---:|---:|
| IFEval strict | 453/541 (83.73%) | 469/541 (86.69%) | **491/541 (90.76%)** |
| HumanEval+ | 147/164 (89.63%) | 149/164 (90.85%) | **155/164 (94.51%)** |
| GPQA Diamond | 164/198 (82.83%) | **170/198 (85.86%)** | 161/198 (81.31%) |
| MATH-500 | 486/500 (97.20%) | **489/500 (97.80%)** | 487/500 (97.40%) |
| MMLU-Pro subset | 565/700 (80.71%) | **587/700 (83.86%)** | 572/700 (81.71%) |
| Equal-weight mean | 86.82% | 89.01% | 89.14% |
| Total correct | 1815 | 1864 | 1866 |
| Truncated | 9 | 37 | 4 |
| Wall time | 3:04:55 | 4:04:14 | 3:10:26 |

## Run evidence

- [Qwen4](../../crucible/20261225T215938.376250Z/quality/summary.json) · Qwen4-35B-A3B EXL3 4.0bpw · crucible 0.45.1 · dflash2
- [NemoChonk](../../nemochonk/loom-q4/20261226T011253.214824Z/quality/summary.json) · mistralai/NemoChonk-Nano-95B-A7B-Preview UD-Q4_K_XL · loom 0.3.0 · mtp
- [Muse-Glimmer](../../muse-glimmer-1.5/libosmos/20261226T052710.758431Z/quality/summary.json) · meta-models/Muse-Glimmer-1.5-30B INT4-Q4_K · libosmos 0.34.3 · dflash2

## Interpretation

All models used low reasoning with two client slots and task-specific generation limits. Reasoning counts toward the limits. Truncated answers remain in the denominator. Tool Eval Bench is scored separately.

IFEval uses strict prompt compliance. MMLU-Pro includes 50 fixed questions from each of 14 subjects. The mean gives each benchmark equal weight. Total correct gives each question equal weight. Wall time includes startup and grading.

## Truncated answers

| Benchmark | Qwen4 | NemoChonk | Muse-Glimmer |
|---|---:|---:|---:|
| IFEval strict | 9 | 20 | 2 |
| HumanEval+ | 0 | 1 | 0 |
| GPQA Diamond | 0 | 5 | 0 |
| MATH-500 | 0 | 4 | 1 |
| MMLU-Pro subset | 0 | 7 | 1 |
