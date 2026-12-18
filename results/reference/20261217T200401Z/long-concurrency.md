# Concurrency with 32,768 input and 2,048 output tokens

These are the [same ten configurations](concurrency.md) with seven waves per workload. C2 runs four waves, C4 runs two and C8 runs one. Each level measures eight requests. A single C8 wave cannot establish the significance of small differences.

The original short workload used chat-formatted prompts of about 3,182 tokens and allowed early stops before 512 output tokens. Long chat pilots stopped early even when asked for extensive answers. To hold output length fixed, the [long run](long-concurrency.json) and [short control](control-concurrency.json) both continue raw engineering notes and C++ source. The control uses the same server allocation and the last part of each excerpt, with exactly 3,182 input and 512 output tokens. Repetition in these sources can favor speculative decoding.

Each cell reports the long result, then its percentage change versus the short raw control and versus the original chat workload, in that order. The first comparison measures the combined effect of longer input and output. The second also changes the task. Decode starts at the first response text in each wave, so later prompt processing can affect it. End-to-end includes all prompt processing.

## Decode (tokens/s)

| Configuration | C2 | C4 | C8 |
|---|---:|---:|---:|
| [Crucible EXL3 DFlash2](../../crucible/20261218T093352.865405Z/waves/scores.jsonl) | 145.29 (-17.6% / +13.0%) | 139.55 (-28.6% / -9.3%) | 125.18 (-29.8% / -22.3%) |
| [Halogen HT4 MTP](../../halogen/20261218T094109.348516Z/waves/scores.jsonl) | 154.31 (-18.2% / +14.3%) | 151.64 (-28.2% / -7.1%) | 162.27 (-38.5% / -20.5%) |
| [Ciru Super DFlash2](../../loom/20261218T094743.551917Z/waves/scores.jsonl) | 198.08 (-22.7% / +27.9%) | 193.74 (-17.8% / +4.5%) | 217.74 (-20.3% / +2.3%) |
| [Ciru MASTERCLASS DFlash2](../../loom/20261218T095430.656328Z/waves/scores.jsonl) | 182.83 (-19.4% / +40.0%) | 200.47 (-14.8% / +23.0%) | 222.90 (-17.4% / +32.2%) |
| [Crucible EXL3 MTP](../../crucible/20261218T100111.037585Z/waves/scores.jsonl) | 148.03 (-14.7% / +18.4%) | 141.55 (-25.5% / -13.1%) | 134.14 (-30.5% / -27.4%) |
| [Ciru Super MTP](../../loom/20261218T100824.909488Z/waves/scores.jsonl) | 168.64 (-18.1% / +2.0%) | 179.57 (-18.5% / -6.5%) | 187.94 (-18.1% / -11.4%) |
| [Ciru MASTERCLASS MTP](../../loom/20261218T101543.767941Z/waves/scores.jsonl) | 170.65 (-19.7% / +9.1%) | 180.97 (-19.7% / -2.9%) | 189.69 (-17.1% / +3.9%) |
| [Loom UD-Q4_K_XL DFlash2](../../loom/20261218T102247.980077Z/waves/scores.jsonl) | 151.00 (-19.2% / +22.3%) | 185.19 (-17.2% / +16.6%) | 181.48 (-15.4% / +8.7%) |
| [CiruHalo Fast102 MTP](../../loom/20261218T102949.820719Z/waves/scores.jsonl) | 148.97 (-20.7% / +6.5%) | 165.24 (-18.5% / +17.7%) | 173.22 (-17.7% / +1.5%) |
| [Loom UD-Q4_K_XL Auto](../../loom/20261218T103730.034284Z/waves/scores.jsonl) | 151.07 (-19.1% / +22.7%) | 170.74 (-24.2% / +9.9%) | 183.35 (-15.8% / +10.5%) |
| Median paired change | -19.1% / +16.4% | -19.1% / +0.8% | -17.9% / +1.9% |

## End-to-end (tokens/s)

| Configuration | C2 | C4 | C8 |
|---|---:|---:|---:|
| [Crucible EXL3 DFlash2](../../crucible/20261218T093352.865405Z/waves/scores.jsonl) | 115.13 (-25.7% / +0.8%) | 123.54 (-32.2% / -14.7%) | 118.11 (-31.6% / -24.4%) |
| [Halogen HT4 MTP](../../halogen/20261218T094109.348516Z/waves/scores.jsonl) | 119.44 (-26.9% / -1.7%) | 132.59 (-32.3% / -13.8%) | 150.61 (-40.0% / -23.3%) |
| [Ciru Super DFlash2](../../loom/20261218T094743.551917Z/waves/scores.jsonl) | 122.78 (-12.9% / +21.2%) | 129.18 (-38.2% / -23.5%) | 140.95 (-44.8% / -30.1%) |
| [Ciru MASTERCLASS DFlash2](../../loom/20261218T095430.656328Z/waves/scores.jsonl) | 117.69 (-10.4% / +34.3%) | 134.27 (-35.8% / -10.6%) | 145.57 (-42.2% / -9.7%) |
| [Crucible EXL3 MTP](../../crucible/20261218T100111.037585Z/waves/scores.jsonl) | 115.87 (-24.5% / +4.0%) | 124.42 (-29.7% / -18.5%) | 125.90 (-32.4% / -29.3%) |
| [Ciru Super MTP](../../loom/20261218T100824.909488Z/waves/scores.jsonl) | 113.40 (-19.9% / +3.6%) | 122.73 (-37.3% / -29.5%) | 127.83 (-41.0% / -36.5%) |
| [Ciru MASTERCLASS MTP](../../loom/20261218T101543.767941Z/waves/scores.jsonl) | 115.82 (-21.2% / +13.4%) | 125.34 (-37.5% / -26.0%) | 130.62 (-39.6% / -24.3%) |
| [Loom UD-Q4_K_XL DFlash2](../../loom/20261218T102247.980077Z/waves/scores.jsonl) | 105.61 (-2.5% / +41.7%) | 133.39 (-33.6% / -8.5%) | 132.94 (-34.9% / -16.2%) |
| [CiruHalo Fast102 MTP](../../loom/20261218T102949.820719Z/waves/scores.jsonl) | 100.32 (-8.3% / +8.8%) | 116.10 (-36.1% / -8.0%) | 121.21 (-39.2% / -25.0%) |
| [Loom UD-Q4_K_XL Auto](../../loom/20261218T103730.034284Z/waves/scores.jsonl) | 108.20 (-6.3% / +40.6%) | 125.84 (-37.8% / -11.6%) | 134.32 (-35.1% / -14.8%) |
| Median paired change | -16.4% / +11.1% | -35.9% / -14.3% | -39.4% / -24.3% |

## Median time to first text (seconds)

| Configuration | C2 | C4 | C8 |
|---|---:|---:|---:|
| [Crucible EXL3 DFlash2](../../crucible/20261218T093352.865405Z/waves/scores.jsonl) | 11.85 (+816.6% / +819.0%) | 21.56 (+921.2% / +931.7%) | 41.44 (+938.7% / +954.1%) |
| [Halogen HT4 MTP](../../halogen/20261218T094109.348516Z/waves/scores.jsonl) | 11.89 (+778.7% / +782.3%) | 20.48 (+903.8% / +901.5%) | 37.73 (+897.5% / +916.5%) |
| [Ciru Super DFlash2](../../loom/20261218T094743.551917Z/waves/scores.jsonl) | 18.68 (+976.4% / +954.6%) | 27.35 (+857.2% / +882.5%) | 53.94 (+968.2% / +980.9%) |
| [Ciru MASTERCLASS DFlash2](../../loom/20261218T095430.656328Z/waves/scores.jsonl) | 18.29 (+969.4% / +942.0%) | 26.13 (+837.2% / +842.5%) | 51.61 (+931.3% / +937.1%) |
| [Crucible EXL3 MTP](../../crucible/20261218T100111.037585Z/waves/scores.jsonl) | 12.43 (+912.2% / +867.1%) | 22.46 (+948.1% / +978.2%) | 42.29 (+958.8% / +976.3%) |
| [Ciru Super MTP](../../loom/20261218T100824.909488Z/waves/scores.jsonl) | 16.89 (+878.0% / +882.2%) | 27.34 (+844.4% / +878.0%) | 54.06 (+971.2% / +984.4%) |
| [Ciru MASTERCLASS MTP](../../loom/20261218T101543.767941Z/waves/scores.jsonl) | 16.26 (+852.3% / +839.4%) | 26.04 (+820.5% / +824.0%) | 51.61 (+944.1% / +929.7%) |
| [Loom UD-Q4_K_XL DFlash2](../../loom/20261218T102247.980077Z/waves/scores.jsonl) | 16.32 (+921.7% / +909.9%) | 22.63 (+785.8% / +794.0%) | 44.40 (+884.3% / +874.0%) |
| [CiruHalo Fast102 MTP](../../loom/20261218T102949.820719Z/waves/scores.jsonl) | 19.06 (+871.4% / +939.0%) | 27.16 (+818.0% / +816.0%) | 53.57 (+921.7% / +921.5%) |
| [Loom UD-Q4_K_XL Auto](../../loom/20261218T103730.034284Z/waves/scores.jsonl) | 16.22 (+884.9% / +899.6%) | 22.50 (+782.8% / +773.6%) | 44.02 (+864.2% / +870.9%) |
| Median paired change | +881.5% / +890.9% | +840.8% / +860.2% | +935.0% / +933.4% |

## Minimum peak stream overlap and cache reporting

| Profile | Workload | C2 | C4 | C8 | Cache hits / unknown (of 24) |
|---|---|---:|---:|---:|---:|
| Crucible EXL3 DFlash2 | [32K](../../crucible/20261218T093352.865405Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Crucible EXL3 DFlash2 | [Control](../../crucible/20261218T104439.199687Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Halogen HT4 MTP | [32K](../../halogen/20261218T094109.348516Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Halogen HT4 MTP | [Control](../../halogen/20261218T104618.505152Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Ciru Super DFlash2 | [32K](../../loom/20261218T094743.551917Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Ciru Super DFlash2 | [Control](../../loom/20261218T104821.507998Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Ciru MASTERCLASS DFlash2 | [32K](../../loom/20261218T095430.656328Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Ciru MASTERCLASS DFlash2 | [Control](../../loom/20261218T104956.815645Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Crucible EXL3 MTP | [32K](../../crucible/20261218T100111.037585Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Crucible EXL3 MTP | [Control](../../crucible/20261218T105130.399810Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Ciru Super MTP | [32K](../../loom/20261218T100824.909488Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Ciru Super MTP | [Control](../../loom/20261218T105317.083566Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Ciru MASTERCLASS MTP | [32K](../../loom/20261218T101543.767941Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Ciru MASTERCLASS MTP | [Control](../../loom/20261218T105456.458272Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Loom UD-Q4_K_XL DFlash2 | [32K](../../loom/20261218T102247.980077Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Loom UD-Q4_K_XL DFlash2 | [Control](../../loom/20261218T105630.301030Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| CiruHalo Fast102 MTP | [32K](../../loom/20261218T102949.820719Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| CiruHalo Fast102 MTP | [Control](../../loom/20261218T105809.316608Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Loom UD-Q4_K_XL Auto | [32K](../../loom/20261218T103730.034284Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
| Loom UD-Q4_K_XL Auto | [Control](../../loom/20261218T105950.564631Z/waves/scores.jsonl) | 2/2 | 4/4 | 8/8 | 0 / 0 |
