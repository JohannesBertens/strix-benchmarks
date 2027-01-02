# Strix Halo concurrency · January 2

The [load data](loads.csv) contain aggregate decode and end-to-end throughput, median time to first text and minimum peak overlap. [Capture map](sources.json) lists 75 new captures and 25 comparison captures. All measured requests were checked for zero reported reuse. Each peak counts overlapping streams between first and last text. Requests waiting for first text are outside this interval.

## Qwen4 independent waves

Each cell gives AR / MTP aggregate decode in tokens/s at the offered load. One new AR launch per engine uses the January 1 MTP configuration. Every load reached full overlap except FAF, configured with eight slots, which reached 8/16 in both modes.

| Engine | C2 | C4 | C8 | C16 |
|---|---:|---:|---:|---:|
| gufo | 90.9 / 134.8 | 131.1 / 165.7 | 152.1 / 177.0 | 183.6 / 209.6 |
| libosmos | 52.0 / 82.4 | 73.8 / 97.8 | 98.4 / 131.6 | 118.4 / 139.0 |
| libstrix | 71.7 / 83.9 | 95.5 / 129.6 | 120.4 / 141.0 | 141.0 / 166.5 |
| llama.cpp | 63.1 / 85.9 | 72.3 / 106.9 | 78.4 / 98.7 | 90.0 / 116.6 |
| fastasfuck | 75.9 / 115.1 | 98.7 / 133.7 | 120.4 / 154.6 | 120.8 / 160.1 |

## Qwen4 through eight clients

Three fresh launches per mode. The table gives median aggregate C8 decode and the range across launches. Gufo uses eight sessions in this series. The independent sweep uses 16. The gain is the ratio of the two medians minus one. Output changes can affect throughput.

| Engine | AR tok/s | MTP tok/s | MTP gain |
|---|---:|---:|---:|
| gufo | 153.0 (152.9–153.1) | 183.6 (182.0–184.3) | +20.0% |
| libosmos | 101.7 (98.7–102.5) | 143.6 (139.3–143.6) | +41.1% |
| libstrix | 120.3 (113.3–120.9) | 141.1 (139.4–149.0) | +17.3% |
| llama.cpp | 77.6 (72.9–89.1) | 106.3 (99.5–111.4) | +37.0% |
| fastasfuck | 132.5 (120.7–136.0) | 166.1 (161.6–177.1) | +25.3% |

## Gufo matched controls

Each launch uses eight sessions with 36,864 tokens of context per session. All continuation hashes and lengths matched. Median C8 results over three launches, each reaching 8/8.

| Input / output | Mode | Decode tok/s | End to end tok/s | First text, s |
|---|---|---:|---:|---:|
| 3,182 / 512 | ar | 165.96 | 161.18 | 3.65 |
| 3,182 / 512 | mtp | 227.52 | 218.41 | 4.44 |
| 32,768 / 2,048 | ar | 116.96 | 110.91 | 39.04 |
| 32,768 / 2,048 | mtp | 147.07 | 136.77 | 47.25 |

## Greedy agreement

These are exact hashes of streamed text for the eight G prompts at temperature zero with a 512-token cap. Each mode has one serial reference on the same server configuration. Each C8 mode has three launches. Within-mode counts compare every pair of launches. The sample is too small to estimate general task accuracy.

| Engine | Serial AR vs MTP | C8 AR vs MTP | C8 AR repeats | C8 MTP repeats | Serial vs C8 AR | Serial vs C8 MTP |
|---|---:|---:|---:|---:|---:|---:|
| gufo | 8/8 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| libosmos | 8/8 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| libstrix | 0/8 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 |
| llama.cpp | 0/8 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 |
| fastasfuck | 8/8 | 0/24 | 16/24 | 0/24 | 4/24 | 1/24 |

Libstrix already varies with drafting disabled. Llama.cpp changes within mode at C8 despite its earlier repeatability at one client. FAF matches across modes serially on these prompts and diverges under load. This test cannot identify the responsible kernel or isolate scheduling from other numerical effects.

## NemoChonk short chat

One launch per slot setting with an 8,192-token context per slot. Each cell gives aggregate decode and minimum peak overlap at the maximum offered load on that launch. These diagnostic configurations are separate from the published long-context runs.

| Engine | 4 slots | 8 slots | 16 slots |
|---|---:|---:|---:|
| gufo | 140.0 (4/4) | 163.4 (8/8) | 170.8 (16/16) |
| libosmos | 103.3 (4/4) | 120.5 (8/8) | 125.5 (16/16) |
| fastasfuck | 89.4 (4/4) | 97.7 (8/8) | 99.8 (15/16) |

## Flash-Next overlap

Halogen reserves a shared KV pool. The original 73,728 positions admitted two 34,816-position long requests at a time. The server explicitly reported subsequent requests waiting for free positions. Raising the pool to 294,912 for 32K and 65,536 for short and chat restored full overlap. The independent test uses one launch. Chat and long use three. Throughput and first-text figures are launch medians.

| Workload | Minimum peak before → after | Aggregate decode tok/s | Median first text, s |
|---|---|---:|---:|
| short | 4/16 → 16/16 | 91.5 → 101.1 | 39.5 → 15.5 |
| chat | 4/8 → 8/8 | 97.5 → 100.0 | 13.8 → 8.1 |
| 32k | 2/8 → 8/8 | 60.5 → 69.6 | 134.9 → 77.0 |

Gufo diagnostics enabled progress logging. All 16 short and eight long requests were resident at admission. Short peak overlap was 12/16 and long was 5/8. At 32K the server reported 3.1–7.7 ms of queue time and 15.7–193.4 seconds to first text. The staggered prefill and decode timing allowed earlier responses to finish before all streams started. Adding slots alone is unlikely to resolve this.
