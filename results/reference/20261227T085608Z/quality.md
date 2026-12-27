# Matched 250-prompt screen

Scores cover the same fixed 250 prompts. For full captures, only the matching IDs count. Elapsed time includes every prompt in the source capture. This sample is for screening. Reasoning tokens count toward each task limit. Scores include truncated responses. The mean weights the five benchmarks equally. Tool use is scored separately.

| Benchmark | Qwen3.8 Flash-Next | Hy4.1 Flash | Mistral 5 Flash | Qwen4 | NemoChonk | Muse-Glimmer |
|---|---:|---:|---:|---:|---:|---:|
| IFEval strict | 45/50 (90.00%) | 30/50 (60.00%) | 46/50 (92.00%) | 44/50 (88.00%) | 41/50 (82.00%) | 43/50 (86.00%) |
| HumanEval+ | 36/40 (90.00%) | 20/40 (50.00%) | 36/40 (90.00%) | 33/40 (82.50%) | 33/40 (82.50%) | 35/40 (87.50%) |
| GPQA Diamond | 24/30 (80.00%) | 22/30 (73.33%) | 24/30 (80.00%) | 22/30 (73.33%) | 27/30 (90.00%) | 23/30 (76.67%) |
| MATH-500 | 60/60 (100.00%) | 59/60 (98.33%) | 59/60 (98.33%) | 59/60 (98.33%) | 60/60 (100.00%) | 59/60 (98.33%) |
| MMLU-Pro subset | 58/70 (82.86%) | 58/70 (82.86%) | 61/70 (87.14%) | 56/70 (80.00%) | 58/70 (82.86%) | 56/70 (80.00%) |
| Mean | 88.57% | 72.90% | 89.50% | 84.43% | 87.47% | 85.70% |
| Truncated | 0 | 31 | 1 | 0 | 5 | 0 |
| Effort | low | high | low | low | low | low |
| Clients | 1 | 2 | 1 | 2 | 2 | 2 |
| Source prompts | 2103 | 250 | 250 | 2103 | 2103 | 2103 |
| Source elapsed | 7:03:18 | 4:08:04 | 1:25:32 | 3:04:55 | 4:04:14 | 3:10:26 |

## Evidence

- [Qwen3.8 Flash-Next](../../qwen3.8-flash-next/halogen/20261227T085608.422537Z/quality/summary.json)
- [Hy4.1 Flash](../../hy41/fitq2/20261227T181125.495301Z/quality/summary.json)
- [Mistral 5 Flash](../../mistral-5-flash/masterclass/20261227T201014.437518Z/quality/summary.json)
- [Qwen4](../../crucible/20261225T215938.376250Z/quality/summary.json)
- [NemoChonk](../../nemochonk/loom-q4/20261226T011253.214824Z/quality/summary.json)
- [Muse-Glimmer](../../muse-glimmer-1.5/libosmos/20261226T052710.758431Z/quality/summary.json)
