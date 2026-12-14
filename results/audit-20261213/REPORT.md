# Qwen4-35B-A3B on Strix Halo · 13–14 December 2026

See the [release follow-up](UPDATE.md) for the three builds published during this run. The figures below describe the initial version freeze.

**Ciru MASTERCLASS v6.1 MTP led the common 16-client test at 249.7 tokens/s**, up 10.5% from 226.1. All 16 requests overlapped. Halogen MTP followed at 244.6 tokens/s. Their end-to-end rates were closer at 242.0 and 239.3 tokens/s. The best next-token agreement came from Loom UD-Q8_K_XL at **0.05724 KLD and 87.70% top-choice agreement**. CROWN MTP was close at 0.05839 with zero high-confidence disagreements.

The suite measured 314 primary single-request cases across 55 profiles, 24 repeat cases, 224 concurrency measurements, 16 upstream libstrix cases, 11 retrieval checks and 51 KLD captures. Each capture covers all 1,179 usable teacher positions. Of 47 captures with historical data, 43 matched every recorded probability distribution on their shared positions. See [versions and model names](versions.md), [build evidence](verified.txt) and [the scripts](../../scripts/).

**Read the percentages as observations from individual runs.** Power state, warm-up, overlap and the generated token sequence affect speed. All paired single-request prompt lengths matched. Each speed case returned 128 tokens. Of 306 comparable primary outputs, 286 matched exactly. Crucible comparisons use token IDs. Other clients use returned text.

## What changed

- **Crucible 0.44.19** reproduced BF16-relative KLD in AR, MTP and DFlash2. At C16, AR went from 165.2 to 175.1 tokens/s in the isolated repeat. Only four of 24 primary speed outputs matched the earlier version. The six saved input ID files were byte-identical to the earlier fixtures. All six AR outputs matched a second run of this build. Treat version-to-version speed differences as workload-dependent.
- **PaoAI 2.2.0** reduced Q8 KLD from 0.07505 to 0.06900. Top-choice agreement rose from 85.24% to 86.60%, and high-confidence disagreements fell from three to zero. The smaller Q4 change from 0.11917 to 0.11760 came with one additional high-confidence disagreement. Q4 MTP’s 4k prose result recovered from 36.4 to 63.7 tokens/s on repeat, close to the previous 65.6. Four slots cap parallel execution.
- **libosmos 0.29.0** improved the median per-prompt decode rate by 0.4% in AR and 1.8% with MTP. The million-token retrieval slowed from 487 to 263 prompt tokens/s and still returned exactly the requested key. This is a material regression on this run. The older retrieval observation is from 9 December and differs from the shorter speed suite’s baseline.
- **Halogen 0.23.4** had a repeatable AR decode slowdown. Median changes were −13.0% and −13.1%. MTP’s initial +13.2% shrank to +2.0% on repeat. Both native KLD chunk sizes reproduced their baselines. Chunk 8 had lower divergence, while chunk 1,024 had higher top-choice agreement.
- **Loom** reached full overlap on UD-Q4 DFlash2 at every load. The old fixed-memory run serialized the requests. At C16, 95.3 became 195.8 tokens/s. CROWN MTP also went from one active decoder to full overlap at C2 and C4. These comparisons include a change in parallelism. The installed v6.0 runs are historical controls. v6.1 is the new default.
- **libstrix** reproduced both quality results across modes. In the upstream 16-client test all four rates stayed within 1.2% of their baselines. The common longer-prompt service test is shown separately.
- **Gufo** reproduced all nine historical KLD captures. **llama.cpp** now has four first-time KLD measurements. **FastAsFuck** matched every previously comparable probability map and recovered three missing positions.
- **MBufo** is archived following slow performance above 256k. This suite stayed below that ceiling. Q8 KV gave 0.1062 KLD and zero high-confidence disagreements. K8V4 gave 1.5051 and 146 disagreements. Keep historical K8V4 data separate from Q8.

## Quality against BF16

Lower KLD is better. The scorer truncates both distributions at 20 tokens and clamps absent student tokens to the student floor. This is an estimate in nats. The BF16 microbatch repeat scored 0.0397. Agreement is the fraction with the same top choice. Flips count disagreements where BF16’s first choice led the second by at least two nats, across 368 positions. Draft-enabled captures test target predictions on the same prefixes. They cannot establish full-sequence equivalence.

The first two scores use the same positions on both sides. The full score and agreement use every valid current position. Dashes indicate no old observation. [Quality CSV](quality.csv) includes per-window bootstrap intervals, paired deltas, agreement, p95 and exact distribution matches. The prior PaoAI and FastAsFuck captures were shared by mode for each weight set.


| Engine | Profile | Shared n | Prior KL | New paired KL | Full KL | Agreement | Flips |
| --- | --- | --- | --- | --- | --- | --- | --- |
| crucible | crucible-ar | 1179 | 0.11848 | 0.11848 | 0.11848 | 81.76% | 2 |
| crucible | crucible-dflash2 | 1179 | 0.11848 | 0.11848 | 0.11848 | 81.76% | 2 |
| crucible | crucible-mtp | 1179 | 0.11848 | 0.11848 | 0.11848 | 81.76% | 2 |
| fastasfuck | faf-ar | 1176 | 0.12074 | 0.12074 | 0.12947 | 82.44% | 6 |
| fastasfuck | faf-mtp | 1176 | 0.12074 | 0.12074 | 0.12947 | 82.44% | 6 |
| gufo | gufo-q4-ar | 1179 | 0.11577 | 0.11577 | 0.11577 | 81.68% | 6 |
| gufo | gufo-q4-dflash2 | 1179 | 0.11577 | 0.11577 | 0.11577 | 81.68% | 6 |
| gufo | gufo-q4-mtp | 1179 | 0.11577 | 0.11577 | 0.11577 | 81.68% | 6 |
| gufo | gufo-q8-ar | 1179 | 0.07318 | 0.07318 | 0.07318 | 87.36% | 2 |
| gufo | gufo-q8-dflash2 | 1179 | 0.07318 | 0.07318 | 0.07318 | 87.36% | 2 |
| gufo | gufo-q8-mtp | 1179 | 0.07318 | 0.07318 | 0.07318 | 87.36% | 2 |
| gufo | gufo-ud8-ar | 1179 | 0.07252 | 0.07252 | 0.07252 | 87.11% | 3 |
| gufo | gufo-ud8-dflash2 | 1179 | 0.07252 | 0.07252 | 0.07252 | 87.11% | 3 |
| gufo | gufo-ud8-mtp | 1179 | 0.07252 | 0.07252 | 0.07252 | 87.11% | 3 |
| halogen | halogen-chunk1024 | 1179 | 0.18273 | 0.18273 | 0.18273 | 77.78% | 12 |
| halogen | halogen-chunk8 | 1179 | 0.17857 | 0.17857 | 0.17857 | 76.93% | 9 |
| libosmos | libosmos | 294 | 0.07512 | 0.07512 | 0.07037 | 85.84% | 2 |
| libstrix | libstrix-fp8-ar | 1179 | 0.12947 | 0.12947 | 0.12947 | 83.04% | 2 |
| libstrix | libstrix-fp8-mtp | 1179 | 0.12947 | 0.12947 | 0.12947 | 83.04% | 2 |
| libstrix | libstrix-int4-ar | 1179 | 0.20715 | 0.20715 | 0.20715 | 75.74% | 15 |
| libstrix | libstrix-int4-mtp | 1179 | 0.20715 | 0.20715 | 0.20715 | 75.74% | 15 |
| llama.cpp | llama.cpp-q4-ar | — | — | — | 0.11256 | 81.93% | 2 |
| llama.cpp | llama.cpp-q4-mtp | — | — | — | 0.11256 | 81.93% | 2 |
| llama.cpp | llama.cpp-q8-ar | — | — | — | 0.07195 | 86.26% | 1 |
| llama.cpp | llama.cpp-q8-mtp | — | — | — | 0.07195 | 86.26% | 1 |
| loom | crown-ar | 1179 | 0.05839 | 0.05839 | 0.05839 | 86.43% | 0 |
| loom | crown-dflash2 | 1179 | 0.05839 | 0.05839 | 0.05839 | 86.43% | 0 |
| loom | crown-mtp | 1179 | 0.05839 | 0.05839 | 0.05839 | 86.43% | 0 |
| loom | fast-ar | 1179 | 0.17165 | 0.17165 | 0.17165 | 80.24% | 11 |
| loom | fast-mtp | 1179 | 0.17161 | 0.17161 | 0.17161 | 80.24% | 11 |
| loom | v6.1-ar | 1179 | 0.18333 | 0.18333 | 0.18333 | 76.08% | 5 |
| loom | v6.1-dflash2 | 1179 | 0.18344 | 0.18344 | 0.18344 | 76.42% | 5 |
| loom | v6.1-mtp | 1179 | 0.18344 | 0.18344 | 0.18344 | 76.42% | 5 |
| loom | q4km-ar | 1179 | 0.19757 | 0.19757 | 0.19757 | 77.78% | 12 |
| loom | q6-ar | 1179 | 0.06986 | 0.06986 | 0.06986 | 86.68% | 1 |
| loom | q8-ar | 1179 | 0.05724 | 0.05724 | 0.05724 | 87.70% | 1 |
| loom | udnew-ar | 1179 | 0.10221 | 0.10221 | 0.10221 | 82.78% | 2 |
| loom | udnew-auto | 1179 | 0.10221 | 0.10221 | 0.10221 | 82.78% | 2 |
| loom | udnew-dflash2 | 1179 | 0.10221 | 0.10221 | 0.10221 | 82.78% | 2 |
| loom | udnew-mtp | 1179 | 0.10221 | 0.10221 | 0.10221 | 82.78% | 2 |
| loom | ultra-ar | 1179 | 0.05950 | 0.05950 | 0.05950 | 87.36% | 0 |
| loom | ultra-mtp | 1179 | 0.05950 | 0.05950 | 0.05950 | 87.36% | 0 |
| loom | v6.0-ar | 1179 | 0.18333 | 0.18333 | 0.18333 | 76.08% | 5 |
| loom | v6.0-dflash2 | 1179 | 0.18344 | 0.18344 | 0.18344 | 76.42% | 5 |
| loom | v6.0-mtp | 1179 | 0.18344 | 0.18344 | 0.18344 | 76.42% | 5 |
| mbufo | mbufo-k8v4 | 1179 | 1.50506 | 1.50506 | 1.50506 | 38.59% | 146 |
| mbufo | mbufo-q8 | 1179 | 0.10622 | 0.10622 | 0.10622 | 80.83% | 0 |
| paoai | paoai-q4-ar | 1179 | 0.11917 | 0.11760 | 0.11760 | 82.36% | 5 |
| paoai | paoai-q4-mtp | 1179 | 0.11917 | 0.11760 | 0.11760 | 82.36% | 5 |
| paoai | paoai-q8-ar | 1179 | 0.07505 | 0.06900 | 0.06900 | 86.60% | 0 |
| paoai | paoai-q8-mtp | 1179 | 0.07505 | 0.06900 | 0.06900 | 86.60% | 0 |

FastAsFuck’s API suppresses probabilities on end-of-text. Both runs recovered those three rows by changing sampling only when needed and reading the unscaled top probabilities. Each mode also verified five control rows at both sampling settings. The historical comparison uses 1,176 shared positions. On recovered rows the API spells out the end token while the teacher represents it as empty text, which affects the full score. The main table preserves the original scorer’s token representation.

The libosmos resident reader uses one model load and fresh sequence state for every prefix. Before scoring, it produced byte-identical full-vocabulary records on 28 standalone controls, including the longest input. The original CLI read about 28.6 GB from disk in one observed invocation. The same causal and repeatability probes passed. The full current result extends the previous partial sample.

## Single-request speed

Rates are tokens/s. The medians aggregate the six prose and code fixtures. libstrix uses only the two short prompts because its context is 8,192. The percentage is the median change across matched prompts. It can differ from the change between aggregate medians. Loom and FastAsFuck use client timing. Native engines may report internal processing time. Use [speed.csv](speed.csv) for each prompt’s actual token count, rates and output match. Repeats stay separate.


| Engine | Profile | Old prefill | New prefill | Change | Old decode | New decode | Change |
| --- | --- | --- | --- | --- | --- | --- | --- |
| crucible | crucible-ar | 4191 | 4272 | +1.2% | 66.5 | 65.7 | +0.0% |
| crucible | crucible-ar (repeat) | 4191 | 4198 | -0.5% | 66.5 | 66.2 | -1.6% |
| crucible | crucible-dflash2 | 4094 | 4111 | +0.1% | 81.1 | 88.4 | +3.5% |
| crucible | crucible-mtp | 3984 | 3967 | -0.2% | 96.2 | 108.5 | +0.9% |
| crucible | crucible-mtp-fullhead | 3938 | 3958 | -0.0% | 89.9 | 94.6 | -2.4% |
| fastasfuck | faf-ar | 3230 | 3032 | -0.6% | 54.9 | 55.4 | -0.6% |
| fastasfuck | faf-mtp | 3214 | 3177 | -0.2% | 78.2 | 78.5 | +0.4% |
| gufo | gufo-q4-ar | 3716 | 3513 | +0.3% | 57.9 | 55.9 | -2.2% |
| gufo | gufo-q4-dflash2 | 3593 | 3711 | +0.2% | 100.9 | 100.3 | -0.5% |
| gufo | gufo-q4-mtp | 3332 | 3452 | +0.6% | 99.5 | 100.2 | +2.0% |
| gufo | gufo-q8-ar | 3630 | 3488 | -0.2% | 52.1 | 50.7 | -2.6% |
| gufo | gufo-q8-dflash2 | 3595 | 3635 | +0.8% | 87.7 | 86.0 | +0.3% |
| gufo | gufo-q8-mtp | 3194 | 3465 | +5.8% | 87.0 | 86.9 | -0.2% |
| gufo | gufo-ud8-ar | 2985 | 3092 | +1.0% | 39.0 | 38.7 | +0.0% |
| gufo | gufo-ud8-dflash2 | 3081 | 3085 | +0.1% | 78.8 | 77.2 | +2.7% |
| gufo | gufo-ud8-mtp | 2688 | 2737 | +0.1% | 62.3 | 63.0 | +1.1% |
| halogen | halogen-ar | 4040 | 3534 | -0.7% | 69.8 | 60.0 | -13.0% |
| halogen | halogen-ar (repeat) | 4040 | 3517 | -0.2% | 69.8 | 60.9 | -13.1% |
| halogen | halogen-mtp | 3503 | 4008 | +0.2% | 110.2 | 122.4 | +13.2% |
| halogen | halogen-mtp (repeat) | 3503 | 3490 | -0.5% | 110.2 | 116.3 | +2.0% |
| libosmos | libosmos-ar | 1900 | 1984 | +3.7% | 30.3 | 30.4 | +0.4% |
| libosmos | libosmos-mtp | 1953 | 2025 | +3.8% | 54.0 | 55.4 | +1.8% |
| libstrix | libstrix-fp8-ar | — | 3560 | — | — | 50.7 | — |
| libstrix | libstrix-fp8-mtp | — | 3418 | — | — | 65.7 | — |
| libstrix | libstrix-int4-ar | — | 3493 | — | — | 59.4 | — |
| libstrix | libstrix-int4-mtp | — | 2912 | — | — | 83.1 | — |
| llama.cpp | llama.cpp-q4-ar | 782 | 717 | -8.3% | 35.1 | 35.0 | -0.7% |
| llama.cpp | llama.cpp-q4-mtp | 764 | 756 | -1.1% | 46.2 | 49.3 | +1.8% |
| llama.cpp | llama.cpp-q8-ar | 594 | 750 | +1.2% | 33.0 | 32.8 | -0.4% |
| llama.cpp | llama.cpp-q8-mtp | 759 | 752 | +1.3% | 37.2 | 38.3 | +0.5% |
| loom | crown-ar | 3224 | 3224 | -0.0% | 51.9 | 52.5 | -0.6% |
| loom | crown-dflash2 | 3285 | 3275 | +1.5% | 89.3 | 90.6 | -0.9% |
| loom | crown-mtp | 3079 | 3133 | +1.0% | 86.3 | 89.9 | +0.1% |
| loom | fast-mtp | 3598 | 3720 | +4.2% | 105.3 | 104.7 | -1.7% |
| loom | v6.1-ar | 4139 | 4081 | -0.4% | 75.0 | 71.6 | -3.4% |
| loom | v6.1-dflash2 | 3934 | 4087 | +3.1% | 116.2 | 128.5 | +8.8% |
| loom | v6.1-mtp | 3848 | 3898 | +1.3% | 119.1 | 125.4 | +3.8% |
| loom | q4km-mtp | 2677 | 2711 | +2.2% | 78.4 | 78.2 | -0.3% |
| loom | q6-mtp | 2657 | 2653 | -0.0% | 65.2 | 64.7 | +1.2% |
| loom | q8-mtp | 2222 | 2201 | -1.0% | 50.4 | 49.8 | -0.9% |
| loom | udnew-ar | 4536 | 4509 | +0.1% | 56.0 | 55.6 | +0.3% |
| loom | udnew-auto | 4037 | 4129 | +2.2% | 99.6 | 102.1 | +2.0% |
| loom | udnew-dflash2 | 4055 | 4104 | +2.4% | 113.7 | 120.4 | +6.1% |
| loom | udnew-mtp | 4014 | 4112 | +2.8% | 101.9 | 104.8 | +3.1% |
| loom | ultra-mtp | 3504 | 3479 | -0.7% | 83.4 | 83.7 | -0.2% |
| loom | v6.0-ar | 4238 | 4128 | -2.5% | 72.1 | 70.5 | -0.4% |
| loom | v6.0-dflash2 | 4091 | 4070 | +2.8% | 117.3 | 118.6 | +1.2% |
| loom | v6.0-mtp | 4088 | 3843 | -2.6% | 115.7 | 125.3 | +8.8% |
| mbufo | mbufo-k8v4-ar | 2837 | 2871 | +1.0% | 58.3 | 58.2 | +0.0% |
| mbufo | mbufo-k8v4-dflash2 | 2796 | 2728 | -1.6% | 64.8 | 62.6 | -6.5% |
| mbufo | mbufo-k8v4-mtp | 2752 | 2754 | -0.0% | 71.1 | 70.8 | -0.0% |
| mbufo | mbufo-q8-ar | 2831 | 2837 | -0.3% | 58.6 | 59.8 | +0.9% |
| mbufo | mbufo-q8-dflash2 | 2805 | 2807 | +0.1% | 76.2 | 78.2 | +0.4% |
| mbufo | mbufo-q8-mtp | 2710 | 2716 | +0.2% | 81.4 | 79.4 | -3.6% |
| paoai | paoai-q4-ar | 2342 | 2244 | -1.8% | 44.7 | 43.1 | -2.2% |
| paoai | paoai-q4-mtp | 2236 | 2201 | -0.0% | 69.2 | 64.2 | -6.6% |
| paoai | paoai-q4-mtp (repeat) | 2236 | 2197 | -0.5% | 69.2 | 66.9 | -3.3% |
| paoai | paoai-q8-ar | 2436 | 2394 | -1.1% | 40.5 | 40.8 | -0.5% |
| paoai | paoai-q8-mtp | 2366 | 2225 | -2.1% | 60.0 | 60.3 | +0.5% |

## Concurrent streaming

Each cell shows current pooled decode tokens/s and the change from the previous observation. A suffix such as **8/16** gives observed minimum peak decoder overlap when it fell below the offered load. C2 and C4 pool four and two waves respectively. C8 and C16 each use one wave, with up to 512 output tokens per request. The final column includes prompt and queue time. [Concurrency CSV](waves.csv) retains both rates, time to first token, output counts and overlap for each pair. The Halogen profile without an 8 suffix uses 16 slots. MBufo AR used eight slots after earlier 16-slot failures. Its C16 comparator is the previous queued measurement.


| Engine | Profile | C2 | C4 | C8 | C16 | C16 end-to-end |
| --- | --- | --- | --- | --- | --- | --- |
| crucible | crucible-ar | 87.2 (-0.1%) | 130.2 (+3.2%) | 161.5 (+2.9%) | 175.1 (+6.0%) | 171.9 |
| crucible | crucible-dflash2 | 103.2 (-6.3%) | 126.1 (+0.1%) | 136.3 (-1.7%) | 167.5 (+2.6%) | 164.6 |
| crucible | crucible-mtp | 119.8 (-5.6%) | 151.7 (-1.1%) | 176.8 (+1.2%) | 201.8 (-1.3%) | 197.3 |
| fastasfuck | faf-ar | 68.5 (-6.3%) | 87.3 (-5.2%) | 120.2 (+6.5%) | 112.6 (-0.1%) **8/16** | 111.2 |
| fastasfuck | faf-mtp | 104.7 (+0.7%) | 109.5 (-8.1%) | 129.4 (-0.3%) | 131.5 (+1.0%) **8/16** | 127.4 |
| gufo | gufo-q4-ar | 74.1 (-0.9%) | 104.8 (-0.4%) | 122.2 (-0.5%) | 126.8 (+0.1%) | 125.2 |
| gufo | gufo-q4-dflash2 | 117.2 (+0.1%) | 140.5 (+0.2%) | 151.9 (+0.3%) | 156.0 (+0.3%) | 153.7 |
| gufo | gufo-q4-mtp | 112.9 (+1.3%) | 137.3 (+1.2%) | 146.8 (+1.4%) **7/8** | 153.3 (+0.8%) | 150.9 |
| gufo | gufo-q8-ar | 68.9 (-0.8%) | 87.3 (-0.1%) | 117.2 (+0.4%) | 111.8 (-0.2%) | 110.6 |
| gufo | gufo-q8-dflash2 | 108.1 (-1.2%) | 114.6 (+0.7%) | 132.9 (+1.9%) | 131.1 (-0.4%) **15/16** | 129.4 |
| gufo | gufo-q8-mtp | 105.7 (+0.9%) | 111.5 (+1.1%) | 129.1 (+0.4%) | 129.0 (+0.3%) | 127.3 |
| gufo | gufo-ud8-ar | 51.3 (-0.1%) | 71.6 (-0.6%) | 93.5 (-0.8%) | 94.9 (-0.0%) | 93.8 |
| gufo | gufo-ud8-dflash2 | 79.7 (+0.2%) | 85.5 (+1.7%) | 90.9 (+0.5%) | 91.8 (-0.7%) | 90.9 |
| gufo | gufo-ud8-mtp | 73.0 (+0.9%) | 82.8 (-1.4%) | 87.0 (+1.5%) | 86.3 (+1.3%) | 85.3 |
| halogen | halogen-8-ar | 104.1 (-0.0%) | 139.9 (-0.0%) | 171.9 (-0.1%) | 176.4 (-0.3%) **8/16** | 173.8 |
| halogen | halogen-8-mtp | 151.2 (+12.7%) | 176.0 (+7.4%) | 215.3 (+5.6%) | 217.5 (+4.3%) **8/16** | 213.4 |
| halogen | halogen-ar | 90.1 (-12.9%) | 127.6 (-8.6%) | 163.2 (-5.5%) | 199.3 (-3.9%) | 196.0 |
| halogen | halogen-mtp | 147.2 (+14.0%) | 172.4 (+6.1%) | 212.2 (+3.8%) | 244.6 (-0.1%) | 239.3 |
| libosmos | libosmos-ar | 47.4 (+1.0%) | 67.5 (+1.0%) | 85.3 (+1.9%) | 109.1 (+3.0%) | 103.8 |
| libosmos | libosmos-mtp | 76.1 (+3.2%) | 94.7 (+4.0%) | 125.5 (+6.7%) | 136.3 (+6.1%) | 127.9 |
| libstrix | libstrix-fp8-ar | 69.2 (-1.8%) | 94.1 (-0.0%) | 116.6 (-0.9%) | 144.5 (+2.2%) | 142.2 |
| libstrix | libstrix-fp8-mtp | 87.6 (-1.8%) | 115.5 (-4.7%) | 141.9 (+3.6%) | 173.1 (+0.3%) | 169.8 |
| libstrix | libstrix-int4-ar | 68.1 (-8.1%) | 103.9 (-4.4%) | 128.4 (-1.1%) | 156.0 (-7.6%) | 153.0 |
| libstrix | libstrix-int4-mtp | 100.4 (-1.1%) | 123.6 (-9.6%) | 141.1 (-9.9%) | 178.8 (-9.7%) | 175.0 |
| llama.cpp | llama.cpp-q4-ar | 65.0 (+2.2%) | 73.4 (-0.1%) | 87.5 (+0.1%) | 98.3 (+17.4%) | 90.9 |
| llama.cpp | llama.cpp-q4-mtp | 79.1 (-3.8%) | 76.1 (-12.8%) | 81.9 (+3.7%) | 101.6 (+13.1%) | 93.4 |
| llama.cpp | llama.cpp-q8-ar | 60.4 (+0.2%) | 76.1 (-0.2%) | 78.0 (+15.9%) | 81.1 (+10.1%) | 76.0 |
| llama.cpp | llama.cpp-q8-mtp | 72.2 (+2.7%) | 87.7 (-2.6%) | 92.1 (+4.0%) | 81.7 (+10.7%) | 75.8 |
| loom | crown-ar | 73.4 (-0.3%) | 99.1 (+0.3%) | 118.9 (-7.9%) | 138.9 (-3.0%) | 136.5 |
| loom | crown-dflash2 | 94.7 (-0.4%) | 115.3 (-1.7%) | 123.6 (+2.7%) | 158.6 (-1.8%) | 155.1 |
| loom | crown-mtp | 115.8 (+39.5%) | 135.4 (+68.5%) | 148.8 (+1.6%) | 180.8 (-0.9%) | 176.5 |
| loom | fast-mtp | 141.4 (-2.7%) | 159.8 (+5.9%) | 170.3 (-6.5%) | 197.5 (+6.5%) | 192.1 |
| loom | v6.1-ar | 100.5 (+0.3%) | 141.0 (+5.0%) | 148.8 (-10.0%) | 192.2 (-5.2%) | 187.3 |
| loom | v6.1-dflash2 | 142.4 (+3.6%) | 164.7 (+8.3%) | 160.3 (+3.7%) | 209.7 (+4.6%) | 204.4 |
| loom | v6.1-mtp | 160.8 (+2.6%) | 192.7 (+2.1%) | 214.8 (+15.8%) | 249.7 (+10.5%) | 242.0 |
| loom | q4km-mtp | 113.8 (-0.0%) | 139.0 (-8.0%) | 166.8 (+21.6%) | 179.9 (-2.0%) | 174.7 |
| loom | q6-mtp | 93.7 (-2.9%) | 123.8 (+2.7%) | 147.5 (+1.8%) | 168.8 (+1.8%) | 164.5 |
| loom | q8-mtp | 74.3 (-1.5%) | 99.7 (+9.0%) | 114.4 (+31.8%) | 123.1 (+3.7%) | 119.7 |
| loom | udnew-ar | 67.4 (-3.1%) | 107.7 (-1.6%) | 129.2 (-2.0%) | 173.8 (-1.2%) | 170.2 |
| loom | udnew-auto | 122.2 (-2.2%) | 156.3 (+0.3%) | 166.7 (-0.4%) | 192.3 (+1.5%) | 187.5 |
| loom | udnew-dflash2 | 128.5 (+22.6%) | 163.5 (+56.8%) | 168.5 (+73.1%) | 195.8 (+105.4%) | 190.9 |
| loom | udnew-mtp | 122.7 (+2.8%) | 157.2 (-0.2%) | 166.9 (-0.2%) | 191.0 (+1.5%) | 186.3 |
| loom | ultra-mtp | 99.3 (+2.5%) | 116.6 (-0.9%) | 135.3 (-2.2%) | 164.0 (-6.8%) | 160.0 |
| loom | v6.0-ar | 97.4 (-7.4%) | 131.6 (-7.4%) | 158.9 (-16.5%) | 196.5 (-11.5%) | 191.4 |
| loom | v6.0-dflash2 | 138.2 (-5.2%) | 165.1 (-6.6%) | 156.0 (-10.5%) | 199.5 (-6.7%) | 194.3 |
| loom | v6.0-mtp | 164.5 (-4.7%) | 182.1 (-14.1%) | 195.3 (-16.8%) | 231.1 (+3.2%) | 224.4 |
| mbufo | mbufo-k8v4-ar | 77.5 (+1.4%) | 96.5 (+0.2%) | 111.5 (-0.2%) | 110.0 (+0.6%) **8/16** | 108.7 |
| mbufo | mbufo-k8v4-dflash2 | 65.7 (-16.2%) | 96.3 (+0.5%) | 112.6 (+3.8%) | 109.5 (-0.3%) | 108.1 |
| mbufo | mbufo-k8v4-mtp | 79.8 (-2.2%) | 102.7 (+0.6%) | 109.0 (-0.7%) | 109.1 (+1.1%) | 107.8 |
| mbufo | mbufo-q8-ar | 69.5 (+6.2%) | 83.0 (-3.3%) | 101.0 (+7.3%) | 105.2 (+4.2%) **8/16** | 104.0 |
| mbufo | mbufo-q8-dflash2 | 67.9 (+4.6%) | 88.6 (+0.2%) | 104.6 (+0.9%) | 106.6 (+1.2%) | 105.3 |
| mbufo | mbufo-q8-mtp | 75.8 (+3.5%) | 96.2 (-4.7%) | 105.1 (+0.3%) **7/8** | 101.6 (+0.6%) | 100.4 |
| paoai | paoai-q4-ar | 69.1 (+0.2%) | 101.1 (+9.8%) | 78.1 (—) **4/8** | 80.8 (—) **4/16** | 75.8 |
| paoai | paoai-q4-mtp | 75.3 (-1.8%) | 91.3 (-4.0%) | 81.8 (—) **4/8** | 77.8 (—) **4/16** | 73.0 |
| paoai | paoai-q8-ar | 56.7 (-0.4%) | 83.5 (-1.6%) | 70.8 (—) **4/8** | 72.1 (—) **4/16** | 68.0 |
| paoai | paoai-q8-mtp | 71.1 (-0.9%) | 90.2 (+5.0%) | 77.0 (—) **4/8** | 73.9 (—) **4/16** | 69.3 |

### Upstream libstrix spec_speed

These prompts and generation settings differ from the common concurrency suite. Each cell gives prior → current tokens/s. [Full details](spec.csv)


| Profile | C1 | C4 | C8 | C16 |
| --- | --- | --- | --- | --- |
| libstrix-fp8-ar | 49.5 → 49.7 | 101.3 → 101.4 | 132.2 → 132.5 | 176.1 → 176.5 |
| libstrix-fp8-mtp | 67.3 → 70.2 | 132.5 → 132.4 | 180.3 → 178.6 | 242.0 → 239.8 |
| libstrix-int4-ar | 58.4 → 58.5 | 128.6 → 128.6 | 176.7 → 177.4 | 240.0 → 237.3 |
| libstrix-int4-mtp | 87.0 → 87.0 | 167.1 → 167.2 | 221.3 → 228.2 | 284.3 → 283.5 |

## Cold retrieval

All nine million-token runs found the key, and only libosmos answered with the key alone. The libosmos chat wrapper adds tokens. MBufo used a shorter 253,391-token excerpt. Q8 reached the 16-token answer limit midway through its response, so the exact retrieval result is inconclusive. K8V4 gave a different key. Rates below use native prefill time when available and time to first text otherwise. [Retrieval CSV](retrieval.csv)


| Profile | Input | Prior tok/s | Current tok/s | Seconds | Found | Exact |
| --- | --- | --- | --- | --- | --- | --- |
| v6.1-ar | 1048032 | — | 3680.7 | 284.7 | True | False |
| v6.1-dflash2 | 1048032 | — | 3519.3 | 297.8 | True | False |
| gufo-q4-ar | 1048032 | 2410.9 | 2392.3 | 438.1 | True | False |
| crucible-ar | 1048032 | 2119.1 | 2076.8 | 504.6 | True | False |
| halogen-mtp | 1048032 | 2664.2 | 2651.2 | 395.3 | True | False |
| mbufo-q8-ar | 253391 | — | 2519.1 | 100.6 | False | False |
| mbufo-k8v4-ar | 253391 | — | 2493.9 | 101.6 | False | False |
| paoai-q4-ar | 1048032 | 1696.1 | 1692.6 | 619.2 | True | False |
| paoai-q8-ar | 1048032 | 1709.4 | 1723.1 | 608.2 | True | False |
| faf-ar | 1048032 | 2059.5 | 2225.2 | 471.0 | True | False |
| libosmos-ar | 1048055 | 487.1 | 263.3 | 3980.0 | True | True |

## Reproduction and scope

Read the [setup guide](../../README.md) first. Each CSV points to a new run under `results/` and identifies its earlier input relative to the historical log directory. The supplied [comparison code](compare.py) takes that historical directory as its argument and runs from the project root. The older raw inputs are separate. The CSVs include their measured baselines.

The runner checked models and worker readiness, started each phase independently and logged failures. The first libosmos startup attempts ended during model loading. Readiness polling fixed this. Two PaoAI Q4 captures passed revalidation after the coverage check was corrected for the empty teacher row. The three FastAsFuck gaps were recovered in dedicated KLD retries. The first Crucible AR concurrency pass overlapped background checksums, so the table uses the isolated repeat. Only measured evidence and reviewed metadata are published. Binary dumps and startup logs stay local.
