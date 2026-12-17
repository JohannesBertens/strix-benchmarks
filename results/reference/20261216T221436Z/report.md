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
| [hon6](../../hon6/20261216T223103.144880Z/kld/scores.json) | 7c144af9 | 0.051580 | 91.18% | — | — |
| [strix-llama](../../strix-llama/20261216T223250.709401Z/kld/scores.json) | b13721 | 0.040418 | 91.71% | — | — |
| [gfx1151](../../gfx1151/20261216T223446.908697Z/kld/scores.json) | 59b7165+4bf73a8a | 0.044258 | 91.65% | — | — |
| [snailgufo](../../snailgufo/20261217T005716.592509Z/kld/scores.json) | c4724bfc+379edb60 | 0.039762 | 92.12% | — | — |
| [brane](../../brane/20261217T011157.446492Z/kld/scores.json) | e0174b09 | 0.337260 | 75.87% | — | — |
| [strix-qwen4](../../strix-qwen4/20261217T010417.156613Z/kld/scores.json) | 96959d64 | 0.042713 | 91.57% | — | — |
| [abyss](../../abyss/20261217T021017.755995Z/kld/scores.json) | d573be60 | 0.078294 | 88.41% | — | — |
| [ugollm](../../ugollm/20261217T011514.299319Z/kld/scores.json) | 9d1ca383 | 0.040742 | 91.85% | — | — |
| [ciru](../../loom/20261217T012343.177776Z/kld/scores.json) | 0.3.0 | 0.079826 | 87.74% | — | — |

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
| [hon6](../../hon6/20261217T020002.754706Z/speed/summary.json) | 42.4 | 42.0 | 40.7 | 39.8 | 35.2 | 32.5 | 18/18 |
| [strix-llama](../../strix-llama/20261217T021240.616577Z/speed/summary.json) | 42.8 | 42.4 | 42.1 | 41.7 | 39.7 | 38.7 | 18/18 |
| [gfx1151](../../gfx1151/20261217T022312.380618Z/speed/summary.json) | 42.5 | 41.7 | 36.6 | 34.6 | 25.0 | 21.5 | 18/18 |
| [snailgufo](../../snailgufo/20261217T024156.166608Z/speed/summary.json) | 55.8 | 54.9 | 53.7 | 54.3 | 53.0 | 52.2 | 18/18 |
| [brane](../../brane/20261217T041123.452013Z/speed/summary.json) | 45.0 | 39.9 | 21.7 | 21.0 | 9.7 | 7.9 | 0/18 |
| [strix-qwen4](../../strix-qwen4/20261217T032017.419993Z/speed/summary.json) | 53.5 | 53.8 | 53.2 | 52.8 | 51.4 | 49.4 | 18/18 |
| [abyss](../../abyss/20261217T034610.878596Z/speed/summary.json) | 52.5 | 52.0 | 51.2 | 50.4 | 47.4 | 46.0 | 18/18 |
| [ciru](../../loom/20261217T044526.878730Z/speed/summary.json) | 77.1 | 77.2 | 76.8 | 76.7 | 75.1 | 73.8 | 18/18 |
| [superroc](../../superroc/20261217T043714.162448Z/speed/summary.json) | 64.3 | 64.1 | 63.7 | 63.3 | 57.6 | 48.7 | 18/18 |

### Prefill including time to first token

| Engine | Prose 3,669 | Code 5,079 | Prose 31,269 | Code 43,441 | Prose 126,126 | Code 175,533 | Zero cache |
|---|---:|---:|---:|---:|---:|---:|---:|
| [halogen](../../halogen/20261216T232853.224701Z/speed/summary.json) | 4268.2 | 4282.1 | 4114.4 | 3965.3 | 3223.4 | 3159.5 | 18/18 |
| [crucible](../../crucible/20261217T003828.971613Z/speed/summary.json) | 4221.5 | 4352.1 | 4459.4 | 4289.1 | 3972.0 | 3796.2 | 18/18 |
| [libosmos](../../libosmos/20261217T004550.966917Z/speed/summary.json) | 2414.0 | 2268.2 | 2385.6 | 2373.3 | 2247.7 | 2144.4 | 18/18 |
| [llama.cpp](../../llama.cpp/20261216T235001.797984Z/speed/summary.json) | 1084.3 | 1109.9 | 840.6 | 748.4 | 424.3 | 335.7 | 18/18 |
| [paoai](../../paoai/20261216T233704.171420Z/speed/summary.json) | 3273.3 | 3432.6 | 3635.7 | 3559.9 | 3442.5 | 3295.5 | 18/18 |
| [hon6](../../hon6/20261217T020002.754706Z/speed/summary.json) | 1843.9 | 2932.8 | 3075.3 | 3009.1 | 2923.0 | 2829.3 | 18/18 |
| [strix-llama](../../strix-llama/20261217T021240.616577Z/speed/summary.json) | 2445.2 | 2351.7 | 2379.0 | 2345.9 | 2244.7 | 2189.9 | 18/18 |
| [gfx1151](../../gfx1151/20261217T022312.380618Z/speed/summary.json) | 1282.1 | 1459.9 | 1349.5 | 1343.3 | 1277.2 | 1249.4 | 18/18 |
| [snailgufo](../../snailgufo/20261217T024156.166608Z/speed/summary.json) | 2803.1 | 3087.0 | 3386.7 | 3398.6 | 3131.4 | 3021.7 | 18/18 |
| [brane](../../brane/20261217T041123.452013Z/speed/summary.json) | 1917.6 | 1843.8 | 1508.4 | 1379.1 | 868.7 | 711.4 | 0/18 |
| [strix-qwen4](../../strix-qwen4/20261217T032017.419993Z/speed/summary.json) | 1933.8 | 1872.8 | 1680.3 | 1612.4 | 1298.5 | 1172.7 | 18/18 |
| [abyss](../../abyss/20261217T034610.878596Z/speed/summary.json) | 871.0 | 869.4 | 852.8 | 843.9 | 832.9 | 825.3 | 18/18 |
| [ciru](../../loom/20261217T044526.878730Z/speed/summary.json) | 4010.2 | 3998.9 | 3955.5 | 3887.8 | 3734.0 | 3617.5 | 18/18 |
| [superroc](../../superroc/20261217T043714.162448Z/speed/summary.json) | 3658.4 | 3683.6 | 3371.5 | 3280.4 | 3162.3 | 2910.1 | 18/18 |


## Interpretation and exclusions

- Halogen, Crucible and libosmos matched their prior mean KL to six decimals.
  llama.cpp Q4 rose by 0.001504 nats. The paired window interval excludes zero
  on this sample. Its top-1 agreement changed by only 0.04 percentage points.
- `ciru` is the [Ciru Super](../../../ENGINE-SURVEY.md) overlay on MASTERCLASS v6.1
  with Loom 0.3.0. Its speed and KL include both the program and the pack.
  The [earlier CROWN result](../20261216T132017Z/report.md) used different weights.
- Brane's G34Mix and Engine Lab's Q4_K captures are high-KL outliers.
  Both use different packs and native execution paths. Recheck against
  a higher precision pack in each engine before attributing the difference
  to a kernel or quantization. Brane's AR path commits only the first row
  of an M=4 calculation. Its [short generations](../../brane/20261217T025445.558085Z/run.json)
  are excluded. The repeat ignored EOS for 128 tokens. Brane's API omitted
  cache counters. Its server log reported no reuse and the adapter disabled
  snapshots. Keep its missing API counts visible.
- Abyss uses a Q4 HQ pack and Q8 KV. Its native perplexity implementation
  skips one prediction at every chunk boundary, so each window fits inside
  the new 2,048-token limit. The earlier capture caught that gap and stopped.
- [Super Roc v1](../../superroc/20261217T024933.221220Z/kld/top5.json)
  returned five candidates per request. All 1,180 student rows were usable,
  with 1,179 matched teacher positions and zero request errors.
  The symmetric top-five KL lower bound was 0.2080 nats and top-1 agreement
  was 72.35%. The BF16 repeat lower bound at the same cutoff was 0.0314.
  The original default scorer requested a top-20 comparison. Use the linked
  top-five rescore of the same raw rows. Keep v1 separate from v2.
- [Engine Lab diagnosis](../../../scripts/strix-lab/README.md) and [unranked v2 KLD](../../strix-lab/20261217T034040.148558Z/kld/scores.json).
  [Speed testing](../../strix-lab/20261217T045616.244315Z/failure.md)
  stopped by request after 4 of 18 measurements. Its single-request AR
  route processed only 36.06–38.34 input tokens/s. The separate KLD run
  completed, using its automatic teacher-forced prompt path.
- [ugollm speed](../../ugollm/20261217T062525.126489Z/speed/speed.jsonl)
  completed two cold requests at peak overlap one with zero cached tokens.
  At 180,224 context and 32-token dynamic chunks, prefill reached 189.0
  and 184.8 tokens/s, below one tenth of the respective peer medians.
  Decode reached 49.7 and 51.0 tokens/s. We stopped before completing the
  32K and 128K cases. Fixed chunks of
  [512](../../ugollm/20261217T063004.984159Z/failure.md) and
  [64](../../ugollm/20261217T063337.137588Z/failure.md) both reached the
  68 GiB service limit during compilation. The quality row uses a separate
  full-logit session and covers all 10,240 positions.
