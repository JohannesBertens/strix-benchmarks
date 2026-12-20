# Qwen4 release follow-up

[Release analysis and reproduction](method.md) · [Run manifest](runs.json) · [Dashboard data](latency.json)

## Four concurrent agents

| libosmos | Wall s | TTFT p50 / p95 / p99 s | Turn p50 / p95 / p99 s | Reuse | Peak | KV tokens | Output |
|---|---:|---:|---:|---:|---:|---:|---:|
| [0.34.2](../../libosmos/20261220T225126.439598Z/agents/turns.json) | 238.1 | 11.11 / 32.23 / 36.20 | 24.47 / 45.95 / 77.26 | 13/28 | 4/4 | 65536 | 7714 |
| [0.34.3](../../libosmos/20261220T225554.202211Z/agents/turns.json) | 108.3 | 0.76 / 11.33 / 16.75 | 8.98 / 22.00 / 33.66 | 28/28 | 4/4 | 262144 | 7714 |

Matching answer hashes on 32/32 turns. Percentiles use the upstream rounded index over 32 turns, so p99 is the maximum. Reuse counts follow-ups reporting any reused tokens. Wall time includes simulated tool waits.

## Independent concurrent requests

| Profile | Clients | Peak | Decode | End-to-end | TTFT p50 / p95 / p99 s | Output | Cached / unknown requests |
|---|---:|---:|---:|---:|---:|---:|---:|
| [libosmos 0.34.2](../../libosmos/20261220T225812.432293Z/waves/waves.jsonl) | 2 | 2 | 78.6 | 71.2 | 2.77 / 2.96 / 2.96 | 4096 | 0 / 0 |
| [libosmos 0.34.2](../../libosmos/20261220T225812.432293Z/waves/waves.jsonl) | 4 | 4 | 99.3 | 93.3 | 4.23 / 5.81 / 5.81 | 4096 | 0 / 0 |
| [libosmos 0.34.2](../../libosmos/20261220T225812.432293Z/waves/waves.jsonl) | 8 | 8 | 132.8 | 127.4 | 7.13 / 11.56 / 11.56 | 4096 | 0 / 0 |
| [libosmos 0.34.2](../../libosmos/20261220T225812.432293Z/waves/waves.jsonl) | 16 | 16 | 145.3 | 142.2 | 12.99 / 22.36 / 23.95 | 8192 | 0 / 0 |
| [libosmos 0.34.3](../../libosmos/20261220T230207.132403Z/waves/waves.jsonl) | 2 | 2 | 77.6 | 70.6 | 2.88 / 2.95 / 2.95 | 4096 | 0 / 0 |
| [libosmos 0.34.3](../../libosmos/20261220T230207.132403Z/waves/waves.jsonl) | 4 | 4 | 96.8 | 91.3 | 4.52 / 6.20 / 6.20 | 4096 | 0 / 0 |
| [libosmos 0.34.3](../../libosmos/20261220T230207.132403Z/waves/waves.jsonl) | 8 | 8 | 126.9 | 122.1 | 7.96 / 13.20 / 13.20 | 4096 | 0 / 0 |
| [libosmos 0.34.3](../../libosmos/20261220T230207.132403Z/waves/waves.jsonl) | 16 | 16 | 139.8 | 137.0 | 14.85 / 26.08 / 28.02 | 8192 | 0 / 0 |
| [halogen 0.23.10](../../halogen/20261220T224924.717809Z/waves/waves.jsonl) | 2 | 2 | 152.7 | 136.0 | 1.60 / 1.64 / 1.64 | 3818 | 0 / 0 |
| [halogen 0.23.10](../../halogen/20261220T224924.717809Z/waves/waves.jsonl) | 4 | 4 | 186.8 | 174.8 | 2.41 / 3.23 / 3.23 | 4096 | 0 / 0 |
| [halogen 0.23.10](../../halogen/20261220T224924.717809Z/waves/waves.jsonl) | 8 | 8 | 235.7 | 226.1 | 4.06 / 6.55 / 6.55 | 4096 | 0 / 0 |
| [halogen 0.23.10](../../halogen/20261220T224924.717809Z/waves/waves.jsonl) | 16 | 16 | 248.7 | 243.3 | 7.60 / 13.00 / 13.93 | 8192 | 0 / 0 |

Rates are aggregate tokens/s. Peak is the minimum peak overlap across waves. Each level has eight requests except C16 with sixteen. Tail values describe these small samples.

## Cold single requests

| Profile | Launches | Fixture | Input | Prefill | Decode |
|---|---:|---|---:|---:|---:|
| [libosmos 0.34.2](../../libosmos/20261220T230606.820874Z/speed/speed.jsonl) | 1 | prose_4k | 3709 | 2406.4 | 40.4 |
| [libosmos 0.34.2](../../libosmos/20261220T230606.820874Z/speed/speed.jsonl) | 1 | code_4k | 5119 | 2276.1 | 68.0 |
| [libosmos 0.34.3](../../libosmos/20261220T230657.271429Z/speed/speed.jsonl) | 3 | prose_4k | 3709 | 2471.0 | 40.6 |
| [libosmos 0.34.3](../../libosmos/20261220T230657.271429Z/speed/speed.jsonl) | 3 | code_4k | 5119 | 2314.0 | 67.9 |
| [libosmos 0.34.3](../../libosmos/20261220T230657.271429Z/speed/speed.jsonl) | 3 | prose_32k | 31309 | 2353.2 | 41.1 |
| [libosmos 0.34.3](../../libosmos/20261220T230657.271429Z/speed/speed.jsonl) | 3 | code_32k | 43481 | 2345.5 | 75.6 |
| [libosmos 0.34.3](../../libosmos/20261220T230657.271429Z/speed/speed.jsonl) | 3 | prose_128k | 126166 | 2242.6 | 43.8 |
| [libosmos 0.34.3](../../libosmos/20261220T230657.271429Z/speed/speed.jsonl) | 3 | code_128k | 175573 | 2126.9 | 83.5 |
| [halogen 0.23.10](../../halogen/20261220T224042.046253Z/speed/speed.jsonl) | 3 | prose_4k | 3669 | 4106.0 | 99.2 |
| [halogen 0.23.10](../../halogen/20261220T224042.046253Z/speed/speed.jsonl) | 3 | code_4k | 5079 | 4390.4 | 175.8 |
| [halogen 0.23.10](../../halogen/20261220T224042.046253Z/speed/speed.jsonl) | 3 | prose_32k | 31269 | 4443.0 | 93.0 |
| [halogen 0.23.10](../../halogen/20261220T224042.046253Z/speed/speed.jsonl) | 3 | code_32k | 43441 | 4387.9 | 161.8 |
| [halogen 0.23.10](../../halogen/20261220T224042.046253Z/speed/speed.jsonl) | 3 | prose_128k | 126126 | 4067.7 | 96.1 |
| [halogen 0.23.10](../../halogen/20261220T224042.046253Z/speed/speed.jsonl) | 3 | code_128k | 175533 | 4034.3 | 162.9 |

Median client tokens/s by fixture, 128 generated tokens and zero reported cache hits per request. Halogen uses HT4 mixed drafting on raw prompts. libosmos uses FP8 inline MTP with chat formatting. No new KLD measurements.
