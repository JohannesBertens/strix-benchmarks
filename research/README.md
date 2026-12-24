# Quality benchmarks for local LLMs on Strix Halo

Research snapshot, 23 December 2026. [Editable runtime calculator](Strix-quality-runtime-planner.xlsx) · [Five-benchmark runner](../scripts/quality/README.md)

## Which tests are industry standards?

There is no universal suite. This selection prioritizes recurring use in model releases, reproducible local grading, cost and coverage of capabilities that next-token divergence cannot establish. The ranking reflects usefulness here, not a measured popularity poll.

- [Meta Llama 3.1](https://huggingface.co/meta-llama/Llama-3.1-8B/blob/main/README.md) reports MMLU, IFEval, GSM8K and programming tests.
- [Qwen3 Thinking](https://huggingface.co/Qwen/Qwen3-30B-A3B-Thinking-2507) includes GPQA, SuperGPQA, AIME, LiveCodeBench and IFEval. [DeepSeek-R1](https://github.com/deepseek-ai/DeepSeek-R1) includes MMLU-Pro, MATH-500 and GPQA Diamond. Its sampling protocol uses 64 generations per question where applicable.
- [Hugging Face Open LLM Leaderboard v2](https://huggingface.co/docs/leaderboards/en/open_llm_leaderboard/about) used IFEval, BBH, MATH Level 5, GPQA, MuSR and MMLU-Pro. It [retired in 2025](https://huggingface.co/spaces/open-llm-leaderboard/open_llm_leaderboard/discussions/1135) after evaluating over 13,000 models.
- [Artificial Analysis](https://artificialanalysis.ai/methodology/intelligence-benchmarking) illustrates the wider shift toward difficult science, long documents, practical coding and tool use.

## Top ten and time per model

Times are estimates for one serial attempt, excluding startup, grading, test execution and retries. Fast assumes 4,000 input and 120 generated tokens/s. Moderate assumes 3,200 and 60. These round the [Qwen4 single-request measurements](../results/reference/20261217T200401Z/report.md). Input/output are mean tokens per request. For eight datasets the input estimate uses [EvalScope](https://evalscope.readthedocs.io/en/latest/benchmarks/mmlu_pro.html) prompt characters divided by 3.5, with HumanEval as a proxy for HumanEval+. LiveCodeBench and RULER inputs and all output lengths are planning assumptions.

| Rank and benchmark | Cases | Input/output | Fast | Moderate | Primary metric |
|---|---:|---:|---:|---:|---|
| 1 [IFEval](https://arxiv.org/abs/2311.07911) | 541 | 60/350 | 26m | 53m | Strict prompt accuracy |
| 2 [MMLU-Pro](https://github.com/TIGER-AI-Lab/MMLU-Pro) | 12,032 | 1420/400 | 12h20 | 23h46 | Choice accuracy |
| 3 [GPQA Diamond](https://github.com/idavidrein/gpqa) | 198 | 240/1500 | 41m | 1h23 | Choice accuracy |
| 4 [MATH-500](https://huggingface.co/datasets/HuggingFaceH4/MATH-500) | 500 | 80/1000 | 1h10 | 2h19 | Equivalent final answer |
| 5 [HumanEval+](https://github.com/evalplus/evalplus) | 164 | 175/250 | 6m | 12m | Pass@1 |
| 6 [LiveCodeBench v6](https://github.com/LiveCodeBench/LiveCodeBench) | 1,055 | 1000/1500 | 3h44 | 7h25 | Code generation pass@1 |
| 7 [RULER 8K](https://github.com/NVIDIA/RULER) | 6,500 | 8192/32 | 4h11 | 5h35 | Task scores by length |
| 8 [AIME 2025](https://evalscope.readthedocs.io/en/latest/benchmarks/aime25.html) | 30 | 175/5000 | 21m | 42m | Integer accuracy |
| 9 [GSM8K](https://github.com/openai/grade-school-math) | 1,319 | 560/180 | 36m | 1h10 | Numeric accuracy |
| 10 [MMLU](https://huggingface.co/datasets/cais/mmlu) | 14,042 | 920/4 | 1h02 | 1h23 | Direct-choice accuracy |
| Total | 36,381 | | 24h36 | 44h47 | Report separately |

### What each result means

1. **IFEval** tests objective constraints such as formatting, punctuation, lengths and keyword counts. Report strict and loose scores at prompt and instruction level. Compliance alone cannot verify factuality.
2. **MMLU-Pro** tests 14 subjects with up to ten options. It increases reasoning difficulty over MMLU. Report subjects separately. Worked examples and generated explanations are expensive. A direct answer or zero-shot protocol needs its own label.
3. **GPQA Diamond** uses expert questions in biology, chemistry and physics. Four plausible choices probe specialist reasoning. One question moves the score by 0.51 percentage points.
4. **MATH-500** samples seven subjects and five difficulty levels from [MATH](https://arxiv.org/abs/2103.03874). Equivalent expressions should count. Pin extraction and symbolic comparison because grading errors can mimic regressions.
5. **HumanEval+** extends the unit tests for 164 Python functions roughly 80-fold. Run untrusted programs in isolation. Short, familiar tasks can saturate or appear in training data.
6. **LiveCodeBench** adds algorithms and edge cases from contests. Pin the date window and runtime limits. Full v6 spans May 2023 through April 2025. A recent post-training window reduces exposure risk and changes the comparison population.
7. **RULER** extends needle retrieval with multi-hop tracing, aggregation and question answering. Compare KV cache configurations at fixed lengths. At 500 examples per task across 13 tasks, 32K costs about 15–19 hours and 128K about 60–75 hours assuming constant prefill speed. Real long-context performance can be slower. Pair with [LongBench v2](https://github.com/THUDM/LongBench) for realistic documents.
8. **AIME** tests sustained competition reasoning with integer answers. Each item moves a single pass by 3.33 points. At 5,000 output tokens per answer, 64 samples take roughly 22–44 hours. Keep averaged pass@1 separate from majority voting.
9. **GSM8K** is an inexpensive historical baseline for multi-step word problems. Strong models may reach a ceiling.
10. **MMLU** spans 57 subjects with four options. It supports historical comparisons. Scoring likelihoods and generating a letter require different backend features and timing assumptions.

## Other categories and tools

Consider HellaSwag, ARC-Challenge and BBH for commonsense and logic, IFBench for instruction following, MBPP+ for Python, [BFCL](https://gorilla.cs.berkeley.edu/leaderboard) for tool calls and τ²-Bench or GAIA for multi-turn agents. Terminal-Bench and SWE-bench measure whole agent systems including scaffolding. Review [SWE-bench Verified limitations](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) before using it. Arena-Hard, AlpacaEval and MT-Bench cover conversational preferences and introduce judge dependence. Factuality (SimpleQA, TruthfulQA), multilingual performance (MMMLU, MGSM) and safety (XSTest, HarmBench) require separate coverage.

[LM Evaluation Harness](https://github.com/EleutherAI/lm-evaluation-harness), [EvalScope](https://github.com/modelscope/evalscope) and [LightEval](https://github.com/huggingface/lighteval) cover general evaluation. Check log-probability support before using likelihood tasks. Prefer specialist harnesses for code and long context. [Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai) supports more complex evaluation workflows.

## Scheduling and interpretation

Seconds ≈ cases × trials × (input tokens / prefill rate + generated tokens / decode rate + overhead). Include thinking tokens. At 120 tokens/s, increasing MATH-500 from 1,000 to 8,000 generated tokens changes generation from 69 minutes to 9h16. Measure overlap and cache use before extrapolating concurrent speedups.

- Daily screen (~30–58 min). Fix 100 IFEval, 140 MMLU-Pro, 25 GPQA, 50 MATH, 50 HumanEval+ and 65 RULER 8K cases.
- Final recommendation (~3h06 fast, ~6h moderate). Use all 541 IFEval, 164 HumanEval+, 198 GPQA Diamond and 500 MATH-500, plus 50 per MMLU-Pro category (700). Total 2,103. Add 260 RULER cases each at 8K and 32K for the broader shortlist comparison.
- Publication. Use full datasets, pinned LiveCodeBench dates, multiple context lengths, repeated AIME samples and the repository's complete speed, concurrency and KLD schedules.

Freeze dataset hashes, IDs, order, templates, tokenizer, few-shot examples, seeds, reasoning mode, output caps, grading versions and failure policy. Keep deterministic engine comparisons separate from vendor sampling protocols. Record actual token counts, invalid answers, truncations, effective overlap and correct answers per hour. Compare each question with a matching BF16 run. Report correct-to-incorrect and incorrect-to-correct changes separately alongside accuracy deltas and paired bootstrap intervals or McNemar tests. Equal totals can hide different failures. Next-token KLD and answer correctness measure different properties.
