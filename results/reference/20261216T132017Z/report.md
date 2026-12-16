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
