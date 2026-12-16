# Libstrix KV precision and managed v2 verification

Qwen4-35B-A3B-FP8-mtp1207, Strix Halo, libstrix 0.3.4, AR, prefix caching disabled. All times are client-observed. These tests cover the FP8 checkpoint only.

## Single request

Three fresh launches per cache format, one warm-up per launch. FP8 ran first. All 36 measured requests returned 128 tokens and reported zero reused tokens. Generated text varied across runs despite temperature zero. Compare throughput using the actual token counts.

| Fixture | Prompt IDs | FP8 prefill | BF16 prefill | FP8 decode | BF16 decode |
|---|---:|---:|---:|---:|---:|
| prose_4k | 3,669 | 3621.9 | 3597.5 | 50.14 | 50.14 |
| code_4k | 5,079 | 3782.3 | 3738.0 | 50.41 | 50.31 |
| prose_32k | 31,269 | 3653.5 | 3505.9 | 49.88 | 49.84 |
| code_32k | 43,441 | 3535.9 | 3371.1 | 49.51 | 49.51 |
| prose_128k | 126,126 | 3071.2 | 2991.7 | 48.67 | 48.70 |
| code_128k | 175,533 | 2950.4 | 2894.8 | 48.20 | 48.14 |

Median tokens/s. Full ranges in FP8 [20261216T111246.496555Z](../../libstrix/20261216T111246.496555Z/speed/summary.json) and BF16 [20261216T112919.973431Z](../../libstrix/20261216T112919.973431Z/speed/summary.json).

## Concurrent requests

One eight-wave suite per format, BF16 first. All 80 requests reported zero cache hits. Output lengths vary. The throughput differences are descriptive.

| Clients | Minimum peak overlap FP8 / BF16 | FP8 decode | BF16 decode | FP8 end to end | BF16 end to end |
|---:|---:|---:|---:|---:|---:|
| 2 | 2 / 2 | 63.05 | 65.22 | 59.19 | 61.33 |
| 4 | 4 / 4 | 93.01 | 87.69 | 89.17 | 84.23 |
| 8 | 8 / 8 | 117.76 | 115.84 | 114.92 | 112.07 |
| 16 | 16 / 16 | 141.82 | 134.53 | 139.65 | 132.62 |

Aggregate tokens/s. Full measurements in FP8 [20261216T123241.017595Z](../../libstrix/20261216T123241.017595Z/waves/scores.jsonl) and BF16 [20261216T122251.801232Z](../../libstrix/20261216T122251.801232Z/waves/scores.jsonl).

## Retrieval

One 1,048,032-token prompt per configuration with a 16-token limit. The bounded profile uses one sequence and chunks of 4,096. FP8 uses direct attention reads. Timing differences include kernel selection.

| KV and profile | Time to first text (s) | Found | Exact | Evidence |
|---|---:|---|---|---|
| BF16 original | 576.45 | True | False | [20261216T115149.137662Z](../../libstrix/20261216T115149.137662Z/needle/needle.json) |
| BF16 bounded | 590.88 | True | False | [20261216T124709.795233Z](../../libstrix/20261216T124709.795233Z/needle/needle.json) |
| FP8 direct | 549.00 | True | False | [20261216T130003.900870Z](../../libstrix/20261216T130003.900870Z/needle/needle.json) |

The initial 131,072-context speed attempt could not fit the code prompt. Two FP8 retrieval attempts using default attention dispatch stopped at the host memory guard. These failed runs were retained and excluded.

## Teacher-forced v2 quality

Each complete capture covers 10,240 positions across 20 WikiText windows. [Scores and paired intervals](quality.json) use the frozen Transformers BF16 reference. Comparisons reflect weights, runtime and execution settings together.

| Engine | KL (nats) | Top-1 agreement | Target NLL | Evidence |
|---|---:|---:|---:|---|
| libosmos | 0.028872 | 92.82% | 1.93920 | [20261216T120651.168814Z](../../libosmos/20261216T120651.168814Z/kld/scores.json) |
| libstrix | 0.043583 | 92.42% | 1.94669 | [20261216T121226.702968Z](../../libstrix/20261216T121226.702968Z/kld/scores.json) |
| gufo | 0.040883 | 92.06% | 1.94873 | [20261216T120853.790490Z](../../gufo/20261216T120853.790490Z/kld/scores.json) |
| halogen | 0.066770 | 89.39% | 1.94386 | [20261216T121016.902309Z](../../halogen/20261216T121016.902309Z/kld/scores.json) |
| llama.cpp | 0.042103 | 91.60% | 1.94629 | [20261216T122013.189484Z](../../llama.cpp/20261216T122013.189484Z/kld/scores.json) |

Gufo and llama.cpp used Q4. Libstrix used BF16 KV. The earlier llama.cpp run 20261216T120522.167208Z omitted explicit token positions and is invalid. The corrected run above replaces it. Crucible and Loom were checked on positions 256, 614 and 972 of window 0 only. All six pilot top choices matched the teacher. PaoAI and FastAsFuck remain on v1.
