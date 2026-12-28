# Matched 250-prompt screen

Scores cover the same fixed 250 prompts. For full captures, only the matching IDs count. Elapsed time includes every prompt in the source capture. This sample is for screening. Reasoning tokens count toward each task limit. Scores include truncated responses. The mean weights the five benchmarks equally. Tool use is scored separately.

| Benchmark | DeepSeek V4.1 Flash | Qwen4 | NemoChonk | Muse-Glimmer |
|---|---:|---:|---:|---:|
| IFEval strict | 43/50 (86.00%) | 44/50 (88.00%) | 41/50 (82.00%) | 43/50 (86.00%) |
| HumanEval+ | 35/40 (87.50%) | 33/40 (82.50%) | 33/40 (82.50%) | 35/40 (87.50%) |
| GPQA Diamond | 25/30 (83.33%) | 22/30 (73.33%) | 27/30 (90.00%) | 23/30 (76.67%) |
| MATH-500 | 58/60 (96.67%) | 59/60 (98.33%) | 60/60 (100.00%) | 59/60 (98.33%) |
| MMLU-Pro subset | 59/70 (84.29%) | 56/70 (80.00%) | 58/70 (82.86%) | 56/70 (80.00%) |
| Mean | 87.56% | 84.43% | 87.47% | 85.70% |
| Truncated | 10 | 0 | 5 | 0 |
| Effort | low | low | low | low |
| Clients | 1 | 2 | 2 | 2 |
| Source prompts | 250 | 2103 | 2103 | 2103 |
| Source elapsed | 2:09:49 | 3:04:55 | 4:04:14 | 3:10:26 |

## Evidence

- [DeepSeek V4.1 Flash](../../deepseek-1214/htr-155/20261227T220712.771166Z/quality/summary.json)
- [Qwen4](../../crucible/20261225T215938.376250Z/quality/summary.json)
- [NemoChonk](../../nemochonk/loom-q4/20261226T011253.214824Z/quality/summary.json)
- [Muse-Glimmer](../../muse-glimmer-1.5/libosmos/20261226T052710.758431Z/quality/summary.json)
