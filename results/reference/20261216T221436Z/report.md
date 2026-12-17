# Qwen4-35B-A3B on Strix Halo, December 16–17

The [survey](../../../ENGINE-SURVEY.md) separates publisher claims from these local measurements.
Every row below uses AR. Each full-logit capture has 10,240 positions across 20 independent windows.
The [v2 method](../../../scripts/reference/README.md) uses the Transformers BF16 reference
and groups the remaining probability mass outside 200 selected IDs.

## Teacher-forced quality

The final column compares the same windows on successive versions.
Intervals use 10,000 paired window resamples with seed zero. A dash means
there is no paired v2 baseline. The earlier PaoAI run used v1.

| Engine | Version or build | KL ↓ | Top-1 | Previous KL | Change in KL and 95% interval |
|---|---|---:|---:|---:|---:|
| [halogen](../../halogen/20261216T221436.895690Z/kld/scores.json) | 0.23.5 | 0.066770 | 89.39% | [0.066770](../../halogen/20261216T154251.110229Z/kld/scores.json) | +0.000000 [+0.000000, +0.000000] |
| [crucible](../../crucible/20261216T223925.312857Z/kld/scores.json) | 0.44.33 | 0.047888 | 91.01% | [0.047888](../../crucible/20261216T170224.874870Z/kld/scores.json) | +0.000000 [+0.000000, +0.000000] |
| [libosmos](../../libosmos/20261216T232502.146993Z/kld/scores.json) | 0.30.3 | 0.028872 | 92.82% | [0.028872](../../libosmos/20261216T154610.684822Z/kld/scores.json) | +0.000000 [+0.000000, +0.000000] |
| [llama.cpp](../../llama.cpp/20261216T232634.169600Z/kld/scores.json) | 1.2.0 | 0.043606 | 91.64% | [0.042103](../../llama.cpp/20261216T154906.933885Z/kld/scores.json) | +0.001504 [+0.000296, +0.002608] |
| [paoai](../../paoai/20261216T221545.795894Z/kld/scores.json) | 2.3.0 | 0.043850 | 91.88% | — | — |

## Cold speed

The driver issued one request at a time (peak client overlap 1). No waves
were run here. Cells are client-side median tokens/s over three independent
server launches, with one warm-up per launch. Each launch measured both
text types at each size. The column labels give actual input token counts
on raw routes. libosmos uses its chat route and adds 40 tokens per case.
The last column counts requests reporting zero cached tokens. Missing
reports leave cache use unknown. Follow each link for ranges and text agreement.
The [discarded libosmos attempt](../../libosmos/20261216T234429.854607Z/run.json)
reused persisted slots. The retry disabled slot retention.

### Decode

| Engine | Prose 3,669 | Code 5,079 | Prose 31,269 | Code 43,441 | Prose 126,126 | Code 175,533 | Zero cache |
|---|---:|---:|---:|---:|---:|---:|---:|
| [halogen](../../halogen/20261216T232853.224701Z/speed/summary.json) | 69.4 | 69.6 | 68.0 | 68.5 | 67.1 | 66.3 | 18/18 |
| [crucible](../../crucible/20261217T003828.971613Z/speed/summary.json) | 76.2 | 76.3 | 74.6 | 74.5 | 72.9 | 70.7 | 18/18 |
| [libosmos](../../libosmos/20261217T004550.966917Z/speed/summary.json) | 30.9 | 30.4 | 30.3 | 30.2 | 29.0 | 28.8 | 18/18 |
| [llama.cpp](../../llama.cpp/20261216T235001.797984Z/speed/summary.json) | 43.1 | 42.5 | 37.5 | 35.5 | 25.8 | 22.2 | 18/18 |
| [paoai](../../paoai/20261216T233704.171420Z/speed/summary.json) | 45.2 | 45.3 | 45.2 | 45.2 | 44.1 | 44.2 | 18/18 |

### Prefill including time to first token

| Engine | Prose 3,669 | Code 5,079 | Prose 31,269 | Code 43,441 | Prose 126,126 | Code 175,533 | Zero cache |
|---|---:|---:|---:|---:|---:|---:|---:|
| [halogen](../../halogen/20261216T232853.224701Z/speed/summary.json) | 4268.2 | 4282.1 | 4114.4 | 3965.3 | 3223.4 | 3159.5 | 18/18 |
| [crucible](../../crucible/20261217T003828.971613Z/speed/summary.json) | 4221.5 | 4352.1 | 4459.4 | 4289.1 | 3972.0 | 3796.2 | 18/18 |
| [libosmos](../../libosmos/20261217T004550.966917Z/speed/summary.json) | 2414.0 | 2268.2 | 2385.6 | 2373.3 | 2247.7 | 2144.4 | 18/18 |
| [llama.cpp](../../llama.cpp/20261216T235001.797984Z/speed/summary.json) | 1084.3 | 1109.9 | 840.6 | 748.4 | 424.3 | 335.7 | 18/18 |
| [paoai](../../paoai/20261216T233704.171420Z/speed/summary.json) | 3273.3 | 3432.6 | 3635.7 | 3559.9 | 3442.5 | 3295.5 | 18/18 |

