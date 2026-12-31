# Benchmark schedules and optimizations

## Choose the scope before starting

| Request | Run | Evidence to keep |
|---|---|---|
| Daily screen | Use `speed --short` where supported, then any explicitly requested context check | One warm-up and two 4K samples. Keep these out of the full ranking. |
| Full speed comparison | Use managed `speed` on qualified profiles | Three repeats per prompt, six prompts, 128 generated tokens each, zero reported reuse. Flash-Next Crucible isolates each size on a fresh server. |
| Concurrency | Select the requested workloads and offered levels | Report minimum peak overlap and cache counters. A one-launch independent check and a three-launch matched control have different protocols. |
| Target fidelity | Use the matching model-specific teacher and native probe | Record coverage, build, model and tokenizer hashes, quantization, KV settings, protocol and teacher. Run a separate greedy comparison for each speculative mode. |
| Task accuracy | Use the [quality guide](scripts/quality/README.md) only when requested | Keep the 250-question screen, full suite and Tool Eval with Hard Mode separate. |

For a full publication, include the requested companion measurements, preserve raw runs and [refresh the dashboard](README.md#dashboard-updates). Reuse a target capture only if its inputs, build, execution settings and scoring protocol match. An old score is insufficient for a new build. After a failure, inspect the evidence and retry only the failed phase.

Estimate wall time from a comparable completed run. Include weight staging, checksums, model loading, warm-ups, independent launches and scoring. Track disk reads separately from inference. Avoid simultaneous GPU workloads and staging transfers while timing. The [December release recipes](scripts/halogen/CHECKPOINTS.md) require explicit build selection.

## Historical optimization estimates

The [December 18 analysis](results/reference/20261218T135743Z/optimizations.md) and [launcher intervals](results/reference/20261218T135743Z/runtime.md) are the basis for these estimates. They describe the original matrix.

| Priority | Change | Potential saving |
|---|---|---:|
| 1 | Screen candidates with short prompts before promoting them to full testing | Several hours |
| 2 | Run long prompts once during screening, retain three repeats for publication | 6h 49m |
| 3 | Investigate llama.cpp prefill performance | 3h 13m if doubled |
| 4 | Reuse validated KLD captures for unchanged targets | 1h 31m this run |
| 5 | Optimize Loom's batched logits extraction | Up to several hours |
| 6 | Fail immediately on incorrect completion lengths | Most of one 25-minute failed attempt |

These savings overlap and should be evaluated independently.
