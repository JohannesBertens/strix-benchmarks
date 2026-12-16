# Qwen4 v2 quality and the FP8 checkpoint discrepancy

**The original local libstrix FP8 repack has an embedding mismatch.** Restoring
six tensors moves its BF16-KV KL from 0.043583 to 0.028136. That accounts
for the reversal against Gufo Q4 (0.040883) on v2. Earlier measurements
on that repack remain useful for reproducing the deployed setup. They
cannot establish the fidelity of Qwen's published FP8 weights.

## Matched FP8 comparison

[Checkpoint audit](ple-audit.json) · [Paired scores](controls.json) ·
[Transformers manifest](transformers-fp8/manifest.json)

| Weights and execution | KV | KL ↓ | Top-1 agreement | Target NLL ↓ |
|---|---|---:|---:|---:|
| [Local libstrix repack](../../libstrix/20261216T121226.702968Z/kld/scores.json) | BF16 | 0.043583 | 92.42% | 1.94669 |
| [Local libstrix repack](../20261216T082023Z/baseline/projected/manifest.json) | FP8 | 0.045716 | 91.90% | 1.95016 |
| [Restored libstrix repack](../../libstrix/20261216T152605.196323Z/kld/scores.json) | BF16 | 0.028136 | 92.98% | 1.93686 |
| [Restored libstrix repack](../../libstrix/20261216T153058.807907Z/kld/scores.json) | FP8 | 0.029570 | 93.23% | 1.93620 |
| Original FP8 weights in Transformers BF16 execution | BF16 | 0.028170 | 93.37% | 1.93989 |

The audit checked 64,361 tensors against Qwen revision `96ea0a85`. Six
FP8 n-gram embedding tensors in the served copy contained 480,007,267
additional zero bytes in total. The control restores their original values
in a separate model copy. All 1,556 differing MTP tensors remain unchanged.
Both libstrix variants used 0.3.4, AR and disabled prefix caching.
The audit cannot determine how the mismatch arose or whether another
installation has it.

With BF16 KV the paired KL reduction was 0.01545 (95% interval 0.01034
to 0.02113). With the restored weights, FP8 KV increased KL by 0.00143
(0.00031 to 0.00254). Top-1 agreement moved in the opposite direction.
The Transformers weight control used the same batch, eager attention
and BF16 execution as the teacher. Its KL minus restored libstrix BF16-KV
KL was 0.000034 (−0.00130 to 0.00124). Similar mean KL does not imply
identical token distributions. This experiment cannot attribute the
historical v1 gap numerically or transfer throughput figures to new weights.

## Engine comparisons

[Paired scores and source paths](paired-v2.json) cover 10,240 positions
across the same 20 windows per configuration. Each KL uses the BF16
teacher's 200 IDs and one tail bucket, in nats. Top-1 compares full
vocabulary choices. NLL uses each held-out token. The two independent
prefix exporters, Crucible and Loom, also covered every position.
PaoAI and FastAsFuck remain on v1 because their pinned adapters expose
only top-k. Archived MBufo was excluded.

| Engine and configuration | KL ↓ | Top-1 agreement | Target NLL ↓ |
|---|---:|---:|---:|
| Crucible AR | 0.047888 | 91.01% | 1.94257 |
| Gufo Q4 | 0.040883 | 92.06% | 1.94873 |
| Gufo Q8 | 0.025312 | 93.42% | 1.94096 |
| Gufo UD8 | 0.025337 | 93.35% | 1.94096 |
| Halogen chunk 1024 | 0.066770 | 89.39% | 1.94386 |
| libosmos | 0.028872 | 92.82% | 1.93920 |
| libstrix INT4 BF16 KV | 0.072383 | 89.60% | 1.94259 |
| llama.cpp Q4 | 0.042103 | 91.60% | 1.94629 |
| llama.cpp Q8 | 0.028339 | 93.13% | 1.93982 |
| llama.cpp UD8 | 0.025549 | 93.66% | 1.94253 |
| Loom vision-ar | 0.027940 | 93.08% | 1.94253 |

Gufo UD8 minus Q8 was 0.000025 (−0.00132 to 0.00145). On llama.cpp
UD8 lowered KL by 0.00279 (0.00093 to 0.00466) while target NLL rose.
The UD8 implementations' paired difference includes zero. Intervals use
10,000 paired window resamples without multiple-comparison adjustment.
Avoid ranking near ties or extrapolating these windows to task accuracy.

## Repeatability at fixed settings

All eight profiles produced three byte-identical projected captures per
profile. Every pair had zero bidirectional KL and zero top-1 changes
over all 10,240 positions. [Source files in run order](repeat-sources.json)
are verified against the recorded SHA-256 digests.

- [Crucible](crucible-repeat.json), [Loom](loom-repeat.json), [Gufo Q4](gufo-repeat.json) and [llama.cpp Q4](llama.cpp-repeat.json)
- [Halogen 1024](halogen-repeat.json) and [libosmos](libosmos-repeat.json)
- Libstrix FP8 with BF16 KV on the [original](libstrix-repeat.json) and [restored](restored-libstrix-repeat.json) repacks

This tests fresh processes at the same settings. It does not measure
sensitivity to microbatch size, attention kernels, chunking or changes
to the precision of the KV cache. The hashes cover projected captures,
so differences within the unobserved tail could remain.

## Multi-key retrieval

Both [original](../../libstrix/20261216T155021.583181Z/needle/)
and [restored](../../libstrix/20261216T191944.721854Z/needle/)
FP8 profiles used BF16 KV, AR and zero cached tokens. Each retrieved
all nine keys. Each reply continued beyond the requested numbers,
so neither achieved an exact-format pass. The first three numbers were
sometimes followed by repetitions. The strict order check scores the
entire sequence of eight-digit numbers, including duplicates.

| Prompt IDs | Original, first three in order | Restored, first three in order | Strict order, original / restored |
|---:|---|---|---|
| 261,120 | Yes | No | No / No |
| 523,264 | Yes | Yes | Yes / Yes |
| 1,047,552 | Yes | Yes | No / No |

Each length used one deterministic repeated-filler prompt with keys at
roughly 10%, 50% and 90% depth. This tests retrieval and formatting.
One trial per length is insufficient to rank models by retrieval ability.

## Superseded long-context pilot

The [pilot](long-scores.json) used the final 128 IDs of each speed
fixture body. These included the benchmark instructions. In 128K prose,
an earlier 128-ID segment matched 107 positions, including a repeated
essay instruction. Exclude these pilot scores from engine comparisons.
The [fresh BF16 repeat](long-repeat-scores.json) changed 9 of 768 top
choices. [An earlier interrupted run](long-bf16/failure.md) had only
256 rows and was never scored as a complete capture. Both complete
teacher runs used the 88 GiB allocator cap and chunk size 256.

## Long-context follow-up with held-out text

Each prefix has 128 teacher-forced predictions on prose and 128 on code.
The [BF16 teacher](paired-teacher/manifest.json) and [fresh repeat](paired-repeat.json)
use 256-token chunks. [Halogen 0.23.4](paired-halogen.json) uses 1,024.
KL is in nats on the teacher's selected IDs plus pooled residual mass.
Top-1 counts use the independently recorded winning IDs.

| Prefix IDs | Text | BF16 repeat KL | Repeat matches | Halogen KL | Halogen matches |
|---:|---|---:|---:|---:|---:|
| 4,096 | prose | 0.002564 | 127/128 | 0.053833 | 116/128 |
| 4,096 | code | 0.000000 | 128/128 | 0.012402 | 123/128 |
| 32,768 | prose | 0.004551 | 126/128 | 0.063415 | 118/128 |
| 32,768 | code | 0.001219 | 128/128 | 0.019307 | 121/128 |
| 131,072 | prose | 0.014247 | 123/128 | 0.056464 | 119/128 |
| 131,072 | code | 0.000000 | 128/128 | 0.020605 | 124/128 |

The BF16 repeat changed 8 of 768 top choices and 0 of 510 decided choices.
Halogen changed 47 of 768 top choices and 1 of 510 decided choices.
All eight BF16 changes occurred in prose. Each cell covers one continuation, so these results describe sensitivity on these inputs. Use independent documents before drawing conclusions about context length or ranking engines.
