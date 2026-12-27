# A shorter five-task quality screen

**Recommendation for Strix Halo, 27 December 2026.** Screen new packs on 250 fixed prompts. Keep full-suite accuracy separate. Promote close contenders to the full 2,103 prompts. Preserve the same prompts, temperatures, reasoning settings, graders and per-task budgets so every screened response can count toward a later full run.

## Evidence

The [tinyBenchmarks paper](https://arxiv.org/abs/2402.14992) shows how a calibrated selection of 100 MMLU examples can estimate performance on a much larger set. Its [released estimators](https://github.com/felipemaiapolo/tinyBenchmarks) target particular benchmark and scoring combinations. Their error estimates cannot be transferred directly to our generated-answer MMLU-Pro subset or this five-task mean. The [EleutherAI harness](https://github.com/EleutherAI/lm-evaluation-harness/blob/main/docs/interface.md) supports explicit sample indices and describes a simple example limit as testing only.

We used the [December 25 bounded suite](../results/reference/20261225T215937Z/quality.md) to check three proposed sample sizes locally. Each draw uses the same IDs for Qwen4, NemoChonk and Muse-Glimmer. We sampled without replacement across 1,000 seeds, using proportional quotas by IFEval instruction count, GPQA science domain, MATH difficulty and MMLU-Pro subject. HumanEval+ uses a simple random draw. Each benchmark has equal weight in the mean. All figures below are retrospective simulations on existing answers. They do not measure new inference, engine variability or performance on an unseen model.

| Screen | IFEval | HumanEval+ | GPQA | MATH | MMLU-Pro | Mean absolute error | 95th percentile error | Exact three-model order |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 20 | 16 | 12 | 24 | 28 | 2.58 pp | 6.29 pp | 30.8% |
| 250 | 50 | 40 | 30 | 60 | 70 | 1.61 pp | 3.85 pp | 43.4% |
| 500 | 100 | 80 | 60 | 120 | 140 | 1.01 pp | 2.49 pp | 50.8% |

Errors are absolute differences from the corresponding full five-task mean in percentage points, pooled across 3,000 model and draw pairs per size. The 95th percentile describes this resampling experiment. It is not a confidence guarantee. Full means were 86.82%, 89.01% and 89.14%. The last two are just 0.13 points apart. Even the 500-question sample frequently reverses their order. The 250-question screen has larger errors on individual tasks, averaging 3.63, 3.03, 4.97, 1.52 and 3.47 points respectively in table order.

## Cost and interpretation

The 250-question screen removes 88.1% of prompts. On seed zero, scaling each older task’s wall time by its sampled share of completion tokens gives 24 minutes for Qwen4, 35 for NemoChonk and 22 for Muse-Glimmer, excluding startup. These are estimates for those two-client configurations only. GPQA accounts for much more time per question than the other tests. On the active single-client Halogen run the selected first three tasks took 6.3, 3.9 and 14.8 minutes of recorded request and scoring time respectively.

Use seed zero consistently and keep the original prompt IDs and hashes. The 250-prompt screen has five MMLU-Pro questions in each of 14 subjects. Avoid a first-N slice because the local suite is grouped by subject. A lower reasoning setting or shorter generation cap would change the experiment and prevent direct reuse under the full protocol. Hy4.1 offers high or off through this WarpGrid build. Disabling thinking is a separate ablation.

## Reproduce

From the repository root, use the installed quality environment.

```bash
.cache/quality/env/bin/python scripts/quality/light_study.py
.cache/quality/env/bin/python scripts/quality/light_study.py --ids light
```

The [study script](../scripts/quality/light_study.py) verifies the fixture files and emits either the resampling results or the fixed IDs. It makes no inference requests and leaves the active queue unchanged.
