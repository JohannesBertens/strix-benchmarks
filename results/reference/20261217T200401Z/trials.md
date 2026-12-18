# Finalist workload checks

Five profiles selected before testing. Rates are aggregate tokens/s. C1 is sequential and C8 offers eight simultaneous requests. Overlap counts streams from first to last response text. Decode excludes the first token of each request and spans the earliest first text to the latest last text per batch. End-to-end includes prefill. The [machine-readable results](trials.json) include cache counts, latency and system-wide memory samples. Each profile links to its requests.

## Engineering tasks

Eight [repository tasks](../../../data/engineering.json) cover three one-line edits, three debugging questions and two proposed tool calls. Each ran once at C1 and once at C8. The grader parses JSON and checks patch syntax trees or exact structured answers. It never executes model output. A failed check can mean a formatting error. A valid alternative outside the prescribed syntax can fail. The sample is too small to rank general coding ability.

| Profile | C1 pass | C8 pass | C1 / C8 end-to-end | C1 / C8 median first text (s) | C8 overlap |
|---|---:|---:|---:|---:|---:|
| [Halogen HT4 MTP](../../halogen/20261218T175858.700693Z/coding/batches.jsonl) | 5/8 | 5/8 | 81.5 / 122.0 | 0.33 / 1.12 | 8/8 |
| [Ciru Super DFlash2](../../loom/20261218T175735.223975Z/coding/batches.jsonl) | 6/8 | 5/8 | 63.4 / 98.9 | 0.30 / 1.76 | 8/8 |
| [Ciru MASTERCLASS DFlash2](../../loom/20261218T175656.216495Z/coding/batches.jsonl) | 6/8 | 6/8 | 62.4 / 92.4 | 0.29 / 1.33 | 8/8 |
| [Ciru Super MTP](../../loom/20261218T175821.316242Z/coding/batches.jsonl) | 6/8 | 7/8 | 76.4 / 85.3 | 0.24 / 1.38 | 8/8 |
| [Loom UD-Q4_K_XL DFlash2](../../loom/20261218T180020.174930Z/coding/batches.jsonl) | 4/8 | 4/8 | 110.3 / 156.3 | 0.29 / 1.09 | 8/8 |

## Context scaling at C1

Input sizes are in Ki tokens. Each cell gives decode / end-to-end rates and peak overlap. Each request continues the same source endpoint for 2,048 tokens. Larger inputs repeat earlier source material. C1 uses four prompts and C8 repeats them across eight lanes. A dash means unmeasured. Halogen’s shared 1,048,576-token pool cannot hold eight 128K inputs plus outputs.

| Profile | 4K | 16K | 32K | 64K | 128K | 256K |
|---|---:|---:|---:|---:|---:|---:|
| [Halogen HT4 MTP](../../halogen/20261218T184313.868817Z/scale1/batches.jsonl) | 227.5 / 203.0 (1) | 226.1 / 158.9 (1) | 227.0 / 121.8 (1) | 226.8 / 77.4 (1) | 214.9 / 41.9 (1) | 229.1 / 21.6 (1) |
| [Ciru Super DFlash2](../../loom/20261218T181426.258700Z/scale1/batches.jsonl) | 280.2 / 243.3 (1) | 272.2 / 175.0 (1) | 270.2 / 127.4 (1) | 266.0 / 80.1 (1) | 242.2 / 44.9 (1) | 264.6 / 24.2 (1) |
| [Ciru MASTERCLASS DFlash2](../../loom/20261218T180105.857243Z/scale1/batches.jsonl) | 252.9 / 221.9 (1) | 271.7 / 175.8 (1) | 260.8 / 126.9 (1) | 251.5 / 81.5 (1) | 231.4 / 46.1 (1) | 252.5 / 25.2 (1) |
| [Ciru Super MTP](../../loom/20261218T182807.156201Z/scale1/batches.jsonl) | 181.7 / 165.8 (1) | 181.5 / 131.8 (1) | 181.0 / 103.1 (1) | 180.5 / 70.8 (1) | 170.1 / 41.8 (1) | 169.1 / 23.1 (1) |
| [Loom UD-Q4_K_XL DFlash2](../../loom/20261218T192710.166149Z/scale1/batches.jsonl) | 205.3 / 186.4 (1) | 206.8 / 149.5 (1) | 204.6 / 114.3 (1) | 199.0 / 77.5 (1) | 179.8 / 46.0 (1) | 186.7 / 25.8 (1) |

## Context scaling at C8

Input sizes are in Ki tokens. Each cell gives decode / end-to-end rates and peak overlap. Each request continues the same source endpoint for 2,048 tokens. Larger inputs repeat earlier source material. C1 uses four prompts and C8 repeats them across eight lanes. A dash means unmeasured. Halogen’s shared 1,048,576-token pool cannot hold eight 128K inputs plus outputs.

| Profile | 4K | 16K | 32K | 64K | 128K | 256K |
|---|---:|---:|---:|---:|---:|---:|
| [Halogen HT4 MTP](../../halogen/20261218T203407.086603Z/scale8/batches.jsonl) | 378.2 / 365.6 (8) | 249.2 / 235.5 (8) | 165.1 / 152.8 (8) | 95.1 / 86.4 (8) | — | — |
| [Ciru Super DFlash2](../../loom/20261218T194044.236641Z/scale8/batches.jsonl) | 427.1 / 367.4 (8) | 309.7 / 224.1 (8) | 219.2 / 143.1 (8) | 141.8 / 82.9 (8) | 82.1 / 44.5 (8) | 44.3 / 23.0 (7) |
| [Ciru MASTERCLASS DFlash2](../../loom/20261218T190210.119565Z/scale8/batches.jsonl) | 398.6 / 342.5 (8) | 307.0 / 224.4 (8) | 222.3 / 145.2 (8) | 146.1 / 86.0 (8) | 85.8 / 46.9 (8) | 47.0 / 24.4 (7) |
| [Ciru Super MTP](../../loom/20261218T200648.288903Z/scale8/batches.jsonl) | 320.7 / 287.8 (8) | 248.1 / 190.0 (8) | 188.0 / 129.1 (8) | 128.1 / 78.2 (8) | 77.1 / 43.1 (8) | 42.5 / 22.5 (8) |
| [Loom UD-Q4_K_XL DFlash2](../../loom/20261218T204204.200027Z/scale8/batches.jsonl) | 277.2 / 254.6 (8) | 230.0 / 187.1 (8) | 184.7 / 135.5 (8) | 131.8 / 86.5 (8) | 85.2 / 50.3 (8) | 49.0 / 26.9 (8) |

## Sustained C8

Back-to-back waves for at least five minutes, 4,096 input and 512 output tokens each. First and last rates pool three waves. Latencies are nearest-rank request times in seconds. Peak GTT and minimum available RAM are system-wide GiB sampled once per second after startup. They include other activity.

| Profile | Requests | Seconds | End-to-end | First / last | p95 / p99 | Peak GTT | Min available | Min overlap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Halogen HT4 MTP](../../halogen/20261218T212306.069423Z/soak/batches.jsonl) | 136 | 313 | 222.7 | 223.8 / 219.4 | 18.63 / 18.79 | 35.6 | 72.4 | 8/8 |
| [Ciru Super DFlash2](../../loom/20261218T211127.939647Z/soak/batches.jsonl) | 128 | 301 | 217.9 | 218.1 / 216.4 | 19.00 / 19.11 | 26.1 | 83.3 | 8/8 |
| [Ciru MASTERCLASS DFlash2](../../loom/20261218T210548.267924Z/soak/batches.jsonl) | 120 | 301 | 204.4 | 202.1 / 203.8 | 20.35 / 20.63 | 24.9 | 84.3 | 8/8 |
| [Ciru Super MTP](../../loom/20261218T211711.387758Z/soak/batches.jsonl) | 120 | 320 | 192.1 | 191.6 / 192.2 | 21.50 / 21.68 | 29.0 | 80.4 | 8/8 |
| [Loom UD-Q4_K_XL DFlash2](../../loom/20261218T212908.524780Z/soak/batches.jsonl) | 112 | 303 | 189.1 | 188.6 / 187.2 | 21.92 / 22.13 | 35.7 | 73.5 | 8/8 |

## Prompt reuse at C8 with 16K inputs

Three identical batches with caching requested, each with 16,384 input and 256 output tokens per request. Each cell gives median first text in seconds, then confirmed cache hits / unknown counts / peak overlap out of eight. Latency alone cannot confirm reuse.

| Profile | Cold | Repeat 1 | Repeat 2 |
|---|---:|---:|---:|
| [Halogen HT4 MTP](../../halogen/20261218T214028.713586Z/reuse/batches.jsonl) | 18.50 (0 / 0 / 8) | 18.29 (0 / 0 / 8) | 18.51 (0 / 0 / 8) |
| [Ciru Super DFlash2](../../loom/20261218T213641.037411Z/reuse/batches.jsonl) | 28.52 (0 / 0 / 8) | 10.18 (8 / 0 / 8) | 10.01 (8 / 0 / 8) |
| [Ciru MASTERCLASS DFlash2](../../loom/20261218T213446.526214Z/reuse/batches.jsonl) | 27.97 (0 / 0 / 8) | 9.43 (8 / 0 / 8) | 9.42 (8 / 0 / 8) |
| [Ciru Super MTP](../../loom/20261218T213837.241067Z/reuse/batches.jsonl) | 28.14 (0 / 0 / 8) | 9.89 (8 / 0 / 8) | 9.72 (8 / 0 / 8) |
| [Loom UD-Q4_K_XL DFlash2](../../loom/20261218T214247.111290Z/reuse/batches.jsonl) | 23.78 (0 / 0 / 8) | 8.46 (8 / 0 / 8) | 8.33 (8 / 0 / 8) |

## Prompt reuse at C8 with 64K inputs

Three identical batches with caching requested, each with 65,536 input and 256 output tokens per request. Each cell gives median first text in seconds, then confirmed cache hits / unknown counts / peak overlap out of eight. Latency alone cannot confirm reuse.

| Profile | Cold | Repeat 1 | Repeat 2 |
|---|---:|---:|---:|
| [Halogen HT4 MTP](../../halogen/20261218T220734.679799Z/reuse64/batches.jsonl) | 81.10 (0 / 0 / 6) | 83.49 (0 / 0 / 4) | 82.63 (0 / 0 / 4) |
| [Ciru Super DFlash2](../../loom/20261218T215710.749716Z/reuse64/batches.jsonl) | 106.36 (0 / 0 / 6) | 11.09 (8 / 0 / 8) | 11.05 (8 / 0 / 8) |
| [Ciru MASTERCLASS DFlash2](../../loom/20261218T215232.739343Z/reuse64/batches.jsonl) | 99.33 (0 / 0 / 6) | 10.62 (8 / 0 / 8) | 10.57 (8 / 0 / 8) |
| [Ciru Super MTP](../../loom/20261218T220224.011144Z/reuse64/batches.jsonl) | 105.14 (0 / 0 / 8) | 11.18 (8 / 0 / 8) | 11.01 (8 / 0 / 8) |
| [Loom UD-Q4_K_XL DFlash2](../../loom/20261218T221616.552735Z/reuse64/batches.jsonl) | 84.79 (0 / 0 / 7) | 9.28 (8 / 0 / 8) | 9.29 (8 / 0 / 8) |
