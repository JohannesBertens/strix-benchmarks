# Qwen4 release comparison · 14 December 2026

**With prompt reuse disabled, libosmos MTP gained 6.7% at 16 clients.** Decode rose from 136.2 to 145.4 tokens/s and reached 145.6 on repeat. End-to-end throughput rose from 133.0 to 142.2 tokens/s. All three C16 runs overlapped 16 requests and returned 8,192 tokens.

The original 0.29.3 MTP runs reused all but one input token per request. The 0.29.0 baseline reported zero reuse. That mismatch invalidated the original 60.6% C16 gain and the apparent prefill collapse. The tables below use fresh runs of both versions with conversation caching disabled. All 132 requests reported zero cached tokens. Peak overlap reached 2, 4, 8 and 16 at the corresponding loads.

This extends the [initial suite](REPORT.md) with the three releases available at the 16:01 CET recheck. Each baseline was measured earlier on the same host. The extension covers 44 primary speed cases, 36 concurrency points, eight KLD captures, 16 upstream libstrix points and two million-token lookups. Independent repeats added six speed cases and four concurrency points.

| Engine | Earlier | Updated | C16 result on the common workload |
|---|---|---|---|
| libosmos | 0.29.0 | [0.29.3](https://github.com/mrsirg97-rgb/libosmos/releases/tag/v0.29.3) | MTP improved at every load. AR gained 8.3% at C16. |
| Crucible | 0.44.19 | [0.44.25](https://github.com/jaedync/crucible-strix-halo/releases/tag/v0.44.25) | MTP gained 7.7%, DFlash2 gained 10.7% and AR lost 1.6%. |
| libstrix | 0.3.3 | [0.3.4](https://github.com/asf0/libstrix/releases/tag/v0.3.4) | Int4 MTP gained 7.5%. FP8 MTP lost 6.5%. Both AR profiles gained about 2%. |

## Single requests

Rates are tokens/s. Each cell compares medians. Changes are medians of the per-prompt percentage changes. Every prompt length matched and each response contained 128 tokens. libstrix runs two 4k cases with an 8,192-token limit. The other engines run prose and code at 4k, 32k and 128k.

For libosmos MTP, see the cold speed summaries for [0.29.0](../libosmos/20261214T194510.459179Z/speed/summary.json) and [0.29.3](../libosmos/20261214T194912.254835Z/speed/summary.json). The [original per-prompt CSV](update-speed.csv) retains the superseded MTP rows.

| Profile | Prefill | Change | Decode | Change | Same output |
|---|---|---|---|---|---|
| crucible-ar | 4271.9 → 2531.8 | -39.6% | 65.7 → 64.0 | -2.0% | 0/6 |
| crucible-ar-check | 4271.9 → 2525.2 | -39.4% | 65.7 → 63.2 | -2.9% | 0/6 |
| crucible-dflash2 | 4111.2 → 2501.2 | -38.6% | 88.4 → 109.2 | +20.3% | 0/6 |
| crucible-mtp | 3966.9 → 2413.1 | -38.1% | 108.5 → 99.3 | -7.0% | 0/6 |
| crucible-mtp-fullhead | 3957.8 → 2410.8 | -38.0% | 94.6 → 89.6 | -7.2% | 0/6 |
| libosmos-ar | 1983.7 → 2249.0 | +14.4% | 30.4 → 29.9 | -0.2% | 6/6 |
| libosmos-mtp | 2014.0 → 2305.8 | +14.4% | 55.5 → 55.5 | +0.6% | 6/6 |
| libstrix-fp8-ar | 3559.6 → 3552.9 | +0.2% | 50.7 → 50.7 | +0.0% | 0/2 |
| libstrix-fp8-mtp | 3418.0 → 3562.5 | +4.3% | 65.7 → 66.9 | +1.7% | 0/2 |
| libstrix-int4-ar | 3493.2 → 3579.6 | +3.0% | 59.4 → 59.4 | -0.1% | 1/2 |
| libstrix-int4-mtp | 2911.7 → 3323.1 | +15.0% | 83.1 → 79.0 | -5.9% | 0/2 |

All 12 libosmos primary responses matched. Crucible changed all 24 output sequences on the same saved input IDs. Its AR repeat matched 6/6 outputs from the new build. Only one of eight libstrix responses matched. Generated text and stopping behavior can affect throughput, especially with speculative decoding. These observations cannot isolate a version effect from run variance.

## Concurrent decode

The C2, C4, C8 and C16 columns give updated tokens/s with change from the earlier build. The last columns compare C16 decode and end-to-end throughput. Check rows are repeats.

For libosmos MTP, see the cold concurrency scores for [0.29.0](../libosmos/20261214T193725.091549Z/waves/scores.jsonl), [0.29.3](../libosmos/20261214T194130.498193Z/waves/scores.jsonl) and the [0.29.3 repeat](../libosmos/20261214T195250.592321Z/waves/scores.jsonl). The [original concurrency CSV](update-waves.csv) retains the superseded MTP rows.

| Profile | C2 | C4 | C8 | C16 | C16 decode | C16 end to end | C16 overlap |
|---|---|---|---|---|---|---|---|
| crucible-ar | 90.1 (+3.3%) | 131.6 (+1.0%) | 161.6 (+0.1%) | 172.3 (-1.6%) | 175.1 → 172.3 | 171.9 → 169.1 | 16 → 16 |
| crucible-dflash2 | 128.1 (+24.1%) | 148.8 (+18.0%) | 154.9 (+13.7%) | 185.4 (+10.7%) | 167.5 → 185.4 | 164.6 → 181.5 | 16 → 16 |
| crucible-mtp | 122.9 (+2.6%) | 154.9 (+2.1%) | 174.2 (-1.4%) | 217.3 (+7.7%) | 201.8 → 217.3 | 197.3 → 211.3 | 16 → 16 |
| libosmos-ar | 48.3 (+1.9%) | 69.5 (+3.0%) | 89.9 (+5.4%) | 118.1 (+8.3%) | 109.1 → 118.1 | 103.8 → 112.2 | 16 → 16 |
| libosmos-mtp | 78.5 (+12.5%) | 99.8 (+6.9%) | 131.5 (+7.3%) | 145.4 (+6.7%) | 136.2 → 145.4 | 133.0 → 142.2 | 16 → 16 |
| libosmos-mtp-check | 78.6 (+12.6%) | 99.0 (+6.1%) | 131.3 (+7.2%) | 145.6 (+6.9%) | 136.2 → 145.6 | 133.0 → 142.4 | 16 → 16 |
| libstrix-fp8-ar | 67.5 (-2.4%) | 94.5 (+0.4%) | 117.7 (+1.0%) | 147.9 (+2.4%) | 144.5 → 147.9 | 142.2 → 145.7 | 16 → 16 |
| libstrix-fp8-mtp | 91.6 (+4.6%) | 121.4 (+5.1%) | 147.9 (+4.3%) | 161.9 (-6.5%) | 173.1 → 161.9 | 169.8 → 158.7 | 16 → 16 |
| libstrix-int4-ar | 68.5 (+0.6%) | 108.4 (+4.4%) | 122.0 (-5.0%) | 159.0 (+2.0%) | 156.0 → 159.0 | 153.0 → 156.0 | 16 → 16 |
| libstrix-int4-mtp | 96.9 (-3.4%) | 132.7 (+7.3%) | 142.3 (+0.8%) | 192.2 (+7.5%) | 178.8 → 192.2 | 175.0 → 188.2 | 16 → 16 |

The upstream libstrix client uses a separate workload. It showed smaller C16 changes than the shared suite. Compare within each table. Both releases ran resident PLE, FP8 KV, GPU utilization 0.70, GPU prefill and W4 rescore for GPTQ-Int4. MTP depth was two. [Upstream client results](update-spec.csv)

| libstrix upstream | C1 | C4 | C8 | C16 |
|---|---|---|---|---|
| libstrix-fp8-ar | 49.7 → 49.7 | 101.4 → 101.2 | 132.5 → 132.6 | 176.5 → 176.2 |
| libstrix-fp8-mtp | 70.2 → 70.3 | 132.4 → 131.1 | 178.6 → 182.5 | 239.8 → 237.1 |
| libstrix-int4-ar | 58.5 → 58.4 | 128.6 → 129.0 | 177.4 → 177.5 | 237.3 → 240.4 |
| libstrix-int4-mtp | 87.0 → 86.9 | 167.2 → 167.6 | 228.2 → 219.7 | 283.5 → 280.0 |

## BF16 agreement

All eight captures reproduced the earlier recorded distributions at each of the 1,179 scoreable positions. One of the 1,180 teacher rows is empty. Fixed-prefix agreement can coexist with different free-running responses. The libosmos test uses the shared native reader. [Paired scores and confidence intervals](update-quality.csv)

| Profile | Earlier KLD | Updated KLD | Top choice | High-confidence disagreements |
|---|---|---|---|---|
| libstrix-fp8-mtp | 0.12947 | 0.12947 | 83.04% | 2/368 |
| libstrix-int4-ar | 0.20715 | 0.20715 | 75.74% | 15/368 |
| libstrix-int4-mtp | 0.20715 | 0.20715 | 75.74% | 15/368 |
| libstrix-fp8-ar | 0.12947 | 0.12947 | 83.04% | 2/368 |
| crucible-ar | 0.11848 | 0.11848 | 81.76% | 2/368 |
| crucible-mtp | 0.11848 | 0.11848 | 81.76% | 2/368 |
| crucible-dflash2 | 0.11848 | 0.11848 | 81.76% | 2/368 |
| libosmos | 0.07037 | 0.07037 | 85.84% | 2/368 |

The resident libosmos reader keeps weights loaded and starts a fresh sequence for each prefix. On 0.29.0, all 28 control records matched standalone full-vocabulary output byte for byte. The measured capture took 553 seconds compared with an estimated eight hours at the original rate. On 0.29.3, the first and longest controls passed and the whole phase including validation took 559 seconds. Control hashes are in each run’s `kld/equivalence.json`.

## Million-token retrieval

Found means the response contained the key. Exact requires the key alone. Times are seconds to process the prompt as reported by each engine. [Retrieval data](update-retrieval.csv)

| Profile | Input | Seconds | Prefill tokens/s | Change | Found | Exact |
|---|---|---|---|---|---|---|
| crucible-ar | 1048032 | 504.6 → 664.1 | 2076.8 → 1578.2 | -24.0% | True → True | False → False |
| libosmos-ar | 1048055 | 3980.0 → 3913.6 | 263.3 → 267.8 | +1.7% | True → True | True → True |

## Reproduction

The [build record](update-verified.txt) lists the Crucible archive, server, plugin and native client hashes, libosmos build hashes, and the matching local and registry libstrix image digests. Crucible ships the unified server and plugin. The native timing client was built from the same tagged source. The libstrix memory guard interrupted early FP8 attempts during compilation. The tables use successful phases only, with FP8 timing repeated after compilation.

Follow the [cold libosmos instructions](../../README.md#cold-libosmos-runs) to reproduce the corrected MTP rows. The reruns used eight parallel slots for speed and 16 for waves. The initial comparison script reads the original [run list](progress). Running `.venv/bin/python results/audit-20261213/compare.py --update` from the repository root regenerates the five original CSVs, including the superseded libosmos MTP speed and concurrency rows.

### Why libosmos slows after 524,288 tokens

The last 4,096 tokens up to 524,288 took 2.9 seconds. The next 4,096 took 14.5 seconds, a fivefold increase. See the [0.29.0 timing series](../libosmos/20261214T084315.276079Z/needle/prefill.csv) and [0.29.3 timing series](../libosmos/20261214T174315.614106Z/needle/prefill.csv). These are successive differences of rounded server timestamps from a single cold prompt per release.

The [sparse attention indexer](https://github.com/mrsirg97-rgb/libosmos/blob/v0.29.3/kernels/q4x_qsa.hip#L755-L782) caps score storage at 4,194,304 floats. This model pools four tokens per key. At 524,288 tokens, 131,072 keys fit exactly 32 query rows in that buffer. At 528,384 tokens, 132,096 keys fit only 31. The [optimized kernel requires 32 rows](https://github.com/mrsirg97-rgb/libosmos/blob/v0.29.3/kernels/q4x_qsa.hip#L28). Smaller pieces take a different path. The timing break is consistent with that switch. No kernel-level profile or patched comparison was run.
