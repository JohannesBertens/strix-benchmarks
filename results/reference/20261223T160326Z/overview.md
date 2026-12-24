# Strix Halo quality, speed and next-token fidelity

Each configuration answered the same 2,103 prompts once at temperature zero. The table shows correct answers and accuracy. Bold marks the highest observed score on each test.

| Benchmark | Qwen4 | NemoChonk | Muse-Glimmer |
|---|---:|---:|---:|
| IFEval strict | 429/541 (79.30%) | 457/541 (84.47%) | **485/541 (89.65%)** |
| HumanEval+ | 146/164 (89.02%) | 150/164 (91.46%) | **156/164 (95.12%)** |
| GPQA Diamond | 131/198 (66.16%) | 157/198 (79.29%) | **160/198 (80.81%)** |
| MATH-500 | 469/500 (93.80%) | 485/500 (97.00%) | **486/500 (97.20%)** |
| MMLU-Pro subset | 523/700 (74.71%) | **572/700 (81.71%)** | 570/700 (81.43%) |
| Equal-weight mean | 80.60% | 86.79% | 88.84% |
| Total correct | 1698 | 1821 | 1857 |
| Truncated | 23 | 113 | 24 |
| Wall time | 1:50:27 | 4:15:48 | 5:43:30 |

## Run evidence

- [Qwen4](../../crucible/20261223T135334.648393Z/quality/summary.json) · Qwen4-35B-A3B EXL3 4.0bpw · crucible 0.45.1 · dflash2
- [NemoChonk](../../nemochonk/loom-q4/20261223T160327.390498Z/quality/summary.json) · mistralai/NemoChonk-Nano-95B-A7B-Preview UD-Q4_K_XL · loom 0.3.0 · mtp
- [Muse-Glimmer](../../muse-glimmer-1.5/libosmos/20261223T201926.765550Z/quality/summary.json) · meta-models/Muse-Glimmer-1.5-30B INT4-Q4_K · libosmos 0.34.3 · dflash2

## Interpretation

Qwen4 requested thinking off. NemoChonk and Muse-Glimmer both used their lowest reasoning effort (low). The same token caps include reasoning. Truncated answers remain in the denominator. The comparison includes model, quantization, template and engine differences.

IFEval uses strict prompt compliance. MMLU-Pro includes 50 fixed questions from each of 14 subjects. The mean gives each benchmark equal weight. Total correct gives each question equal weight. Wall time includes startup and grading. The quality driver issued one request at a time. The separate KL runs below measure next-token fidelity.

## Truncated answers

| Benchmark | Qwen4 | NemoChonk | Muse-Glimmer |
|---|---:|---:|---:|
| IFEval strict | 9 | 44 | 13 |
| HumanEval+ | 0 | 3 | 1 |
| GPQA Diamond | 2 | 25 | 1 |
| MATH-500 | 5 | 7 | 3 |
| MMLU-Pro subset | 7 | 34 | 6 |


## NemoChonk single-request speed

Each value is the median of the six prompt medians across three independent launches. Throughput is in tokens per second. The earlier UD-Q4_K_XL run used stock Loom 0.3.0 with four configured rows. Both Ciru releases used Loom 0.3.0+ciru.5 with eight configured rows. All had one request in flight.

| Pack | Decode | Prefill | Decode vs UD-Q4_K_XL | Repeated text matches |
|---|---:|---:|---:|---:|
| [UD-Q4_K_XL](../../nemochonk/loom-q4/20261221T164616.885728Z/speed/summary.json) | 70.1 | 2,850.3 | +0.0% | 6/6 |
| [MASTERCLASS](../../nemochonk/ciru-masterclass/20261224T022505.802522Z/speed/summary.json) | 60.4 | 1,843.2 | -13.8% | 6/6 |
| [CROWN](../../nemochonk/ciru-crown/20261224T025856.699808Z/speed/summary.json) | 51.6 | 1,843.1 | -26.4% | 6/6 |

### Decode by prompt (tokens/s)

| Prompt | UD-Q4_K_XL | MASTERCLASS | CROWN |
|---|---:|---:|---:|
| prose_4k | 69.1 | 64.4 | 53.5 |
| code_4k | 75.8 | 65.8 | 57.9 |
| prose_32k | 65.6 | 60.5 | 49.9 |
| code_32k | 77.9 | 60.4 | 53.4 |
| prose_128k | 60.8 | 47.0 | 39.8 |
| code_128k | 71.2 | 47.9 | 43.5 |

All 54 measured requests used the same six prompt hashes and matching input lengths, generated 128 tokens each and reported zero cached tokens. Repeated text matches are within each pack. Neither Ciru pack was tested with concurrent clients. Quality scores above are for UD-Q4_K_XL only among these three packs.

The first MASTERCLASS attempt (20261224T022236.227271Z) stopped on memory exhaustion before collecting speed samples. Its interrupted status remains in the original capture. The retry and CROWN used a temporary read-only mount with verified blocks to stage the shared experts during loading. Startup and warm-up are excluded. The temporary model files were released after testing. See the [reproduction instructions](../../../scripts/nemochonk/README.md#ciru-masterclass-and-crown-speed-profiles).

During NemoChonk quality testing a separate API validation probe generated one token on the running server. It was excluded from scoring and may have briefly overlapped one timed request.

## NemoChonk next-token fidelity

Lower KL means a closer match to the [native Nano reference](../../../scripts/nemochonk/kld/README.md). The reference uses MXFP4 experts, BF16 dense weights and FP32 exceptions in llama.cpp. These scores include runtime and conversion effects. They do not measure task accuracy.

Each target scored 10,240 of 10,240 positions across 20 fixed WikiText windows, one sequence at a time with drafting disabled. Full KL uses all 262,144 tokens. KL v2 keeps the 200 most probable reference tokens and combines the tail. Both are in nats. The intervals resample whole windows. A confident reference prediction has a logit lead of at least 2.

| Pack | Full KL | 95% interval | KL v2 | Top token agrees | Confident flips |
|---|---:|---:|---:|---:|---:|
| [UD-Q4_K_XL](../../nemochonk/loom-q4/20261221T230709.792617Z/kld/scores.json) | 0.001585 | 0.001382–0.001811 | 0.001501 | 98.02% | 0/4,370 |
| [MASTERCLASS](../../nemochonk/ciru-masterclass/20261224T071412.686157Z/kld/scores.json) | 0.010102 | 0.009275–0.010897 | 0.009700 | 94.63% | 0/4,370 |
| [CROWN](../../nemochonk/ciru-crown/20261224T073210.281993Z/kld/scores.json) | 0.001755 | 0.001528–0.001982 | 0.001666 | 97.77% | 0/4,370 |

### Reference sensitivity

The [paired comparisons](../../nemochonk/sensitivity-ciru-20261224.json) reuse the same target logits. The controls change how the reference processes the same inputs. Each difference below is MASTERCLASS minus CROWN, with a paired 95% bootstrap interval over 20 windows.

| Reference | UD-Q4_K_XL | MASTERCLASS | CROWN | Full KL difference | 95% interval |
|---|---:|---:|---:|---:|---:|
| Baseline | 0.001585 | 0.010102 | 0.001755 | +0.008348 | +0.007655 to +0.009014 |
| 128-token chunks | 0.001474 | 0.010052 | 0.001733 | +0.008319 | +0.007623 to +0.008991 |
| Two slots | 0.001539 | 0.009990 | 0.001717 | +0.008273 | +0.007584 to +0.008910 |

UD-Q4_K_XL was fastest and had the lowest full KL under all three settings. CROWN reduced baseline divergence by 82.6% relative to MASTERCLASS while decoding 14.5% fewer tokens per second. The paired intervals for all three differences exclude zero under each setting. These comparisons apply to the measured configurations and fixed windows.

The Ciru captures used the Gufo 0.42.0 Loom adapter and temporary read-only staging for the verified shared experts. The published evidence includes per-window scores, model and capture hashes, and aggregate results. Reproducing the full calculation requires regenerating the raw logits.
