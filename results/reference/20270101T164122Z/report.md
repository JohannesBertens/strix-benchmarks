# Strix Halo benchmark refresh, January 1

The [manifest](runs.json) selects the current Qwen4 and NemoChonk comparisons. [Dashboard metrics](refresh.json) include prior configurations retained from the December 31 selection. The new captures cover five Qwen4 engines, three NemoChonk engines and three Flash-Next engines. Each speed result uses six fixed prompts, three launches per prompt and 128 output tokens. Short screens and unsuccessful attempts are excluded. All measured speed and independent wave requests reported zero cache reuse.

## Qwen4 greedy reproducibility

Each comparison pairs the same prompt and repeat with the same build and target pack in autoregressive mode. Token comparisons re-encode the streamed text with the pinned tokenizer. Within each mode the three unordered pairs per prompt give 18 comparisons. Six distinct prompts cannot establish a population failure rate.

| Engine and configuration | AR vs MTP | AR repeats | MTP repeats |
|---|---:|---:|---:|
| Gufo 0.46.0 UD-Q4_K_XL | 18/18 | 18/18 | 18/18 |
| libosmos 0.40.0 FP8 | 18/18 | 18/18 | 18/18 |
| libstrix 0.3.7 FP8 local, auto KV | 0/18 | 0/18 | 1/18 |
| llama.cpp 1.3.0 UD-Q4_K_XL | 0/18 | 18/18 | 18/18 |

**Libstrix had an unstable AR baseline.** Responses varied with drafting off. MTP alone cannot account for the mismatches.

**Llama.cpp showed repeatable differences between modes.** Each mode gave identical answers across launches. The first differences occurred at tokens 24, 3, 2, 33, 13 and 84 in fixture order.

FAF 2.3.2 matched all 18 response texts. Some responses did not round-trip to 128 tokens, so this is a separate text check. Its AR score uses v1 symmetric top-20 with 1,179 matched positions. The other four AR targets each matched 10,240 positions under v2. Target KL cannot establish greedy parity.

The independent waves offered 2, 4, 8 and 16 requests. The minimum peak overlap reached every offered load except FAF at 16, where eight overlapped.

## NemoChonk

Gufo 0.46.0, libosmos 0.40.0 and FAF 2.3.2 each passed 12 of 12 exact-answer tasks, matched all 10,240 native MXFP4 reference positions and reached both offered loads of two and four. The libosmos rerun used the same Q8 dense and MXFP4 pack as 0.39.2.

## Flash-Next

[Speed captures](flash-speed.json) and [concurrency series](flash-load.json) record the build, inputs and selected runs. Short independent waves use one launch. The other workloads use three launches apiece. Crucible 0.63.0 bypassed the cache and used ignore_eos on both fixed-length workloads. Every continuation produced the required 512 or 2,048 tokens.

Minimum observed peak overlap is shown in offered-load order 2, 4, 8 and, for independent waves, 16.

| Profile | Independent | Control | Chat | 32K |
|---|---|---|---|---|
| Crucible 0.63.0 | 2, 4, 8, 16 | 2, 4, 8 | 2, 4, 8 | 2, 4, 8 |
| Halogen 0.27.1 | 2, 4, 4, 4 | 2, 4, 8 | 2, 4, 4 | 2, 2, 2 |
| Gufo 0.46.0 | 2, 4, 8, 13 | 2, 4, 8 | 2, 4, 8 | 2, 4, 5 |

Halogen's [Flash-Next KL](../../qwen3.8-flash-next/kld/20261231T225846Z/score.json) covers all 20 windows and 10,240 positions. No matching KL capture is available for Gufo or Crucible. [Full and matched task results](flash-quality.json) use the same [2,103 responses](../../qwen3.8-flash-next/halogen/20261231T230145.523372Z/quality/summary.json), including four truncated responses. The unweighted mean of the five full task accuracies is 89.97%. [Tool Eval Bench](tools.md) graded all 109 scenarios, with five safety warnings. Other models in the tools comparison retain their prior captures.
