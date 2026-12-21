# Four concurrent Qwen4 conversations and KLD v2

**Trial Halogen 0.23.11 HT4 mixed first for latency.** It finished 40.8% sooner than libosmos 0.34.3 FP8 inline MTP on this trace. It also produced 6.3% fewer tokens. Keep libosmos as the fidelity control and compare coding task pass rates before switching production traffic.

[Halogen 0.23.11](https://github.com/peonist-ai/halogen-flash-server/blob/v0.23.11/CHANGELOG.md) was the latest tag checked on December 21. Its release notes describe Loom changes and say other models are unchanged. The [independent 2–16 client and cold prompt tests](../20261220T224042Z/report.md) remain measurements of 0.23.10.

## One run per build, four agents, eight turns each

All times are seconds. Each latency cell gives p50 / p95 / p99 across 32 turns. With this sample, p99 is the slowest turn.

| Build and capture | Wall | First token | Last token | Output tokens | Peak streams | Follow-ups with reuse |
|---|---:|---|---|---:|---:|---:|
| [libosmos 0.34.2](../../libosmos/20261220T225126.439598Z/agents/turns.json) | 238.05 | 11.11 / 32.23 / 36.20 | 24.47 / 45.95 / 77.26 | 7,714 | 4/4 | 13/28 |
| [libosmos 0.34.3](../../libosmos/20261220T225554.202211Z/agents/turns.json) | 108.29 | 0.76 / 11.33 / 16.75 | 8.98 / 22.00 / 33.66 | 7,714 | 4/4 | 28/28 |
| [Halogen 0.23.11](../../halogen/20261221T081322.503838Z/agents/turns.json) | 64.09 | 0.41 / 4.75 / 8.34 | 4.85 / 9.29 / 11.40 | 7,229 | 4/4 | 28/28 |

Halogen replayed the December 20 libosmos workload with the same seed, 98,757 new input IDs, 8,003 total output budget and simulated tool waits. Each agent appends its own replies. Histories diverge across model formats. The native clients time streamed IDs and bypass HTTP formatting. Halogen starts the timer before submitting the first four requests, libosmos just after dispatch. Peak overlap counts simultaneous first-to-last-token intervals. Reuse means a positive cached prefix, which can be partial. Shared KV capacity was 64K, 256K and 128K respectively, with a 64K limit per lane.

Both clients used stop ID 1, the [libosmos server default](https://github.com/mrsirg97-rgb/libosmos/blob/v0.34.3/tools/serve/cli.c) when agent_bench omits --eos. This synthetic workload differs from normal chat. A preliminary Halogen run using Qwen4 stop IDs 248046 and 248044 ended early at 5,002 tokens and is excluded.

## Fresh target-only KLD v2

| Target and scores | Mean KL in nats ↓ | BF16 top-1 agreement ↑ | Coverage |
|---|---:|---:|---|
| [libosmos 0.34.3 FP8](../../libosmos/20261221T082552.987051Z/kld/scores.json) | 0.028872 | 92.82% | 10,240/10,240 |
| [Halogen 0.23.11 HT4](../../halogen/20261221T081430.759142Z/kld/scores.json) | 0.066770 | 89.39% | 10,240/10,240 |

Both autoregressive targets covered 20 causal windows with zero errors against the same BF16 reference, using 200 selected IDs plus tail mass. These scores measure next-token distributions. Coding accuracy and speculative decoding correctness require separate checks.

## Reproduce

Follow the [engine prerequisites](../../../README.md) and [libosmos setup](../20261220T224042Z/method.md). Use the libosmos 0.34.3 checkout in .cache/libosmos-0343 for the workload generator. The Halogen image digest was sha256:51ed7f47a4fa630d5f6ac5b196d3ea1a3c19a198ea8616fa06e2ef21535de3ba. The mixed drafter SHA-256 was a5d6a3d54275f58c314b6232bac245b8fcc282ffb964c39fa81c9a8010ed8c2a. Allow scratch space for one full logit dump per engine.

```bash
podman pull ghcr.io/peonist-ai/halogen-flash-server:0.23.11
MODE=mtp HALOGEN_DF2_FILE="$PWD/.cache/screen/qwen4-35b-a3b-dflash2-mixed.hgn" scripts/halogen/benchmark.sh agents
MODE=ar KLD_VERSION=v2 scripts/halogen/benchmark.sh kld
MODE=ar KLD_VERSION=v2 scripts/libosmos/benchmark.sh kld
.venv/bin/python scripts/common/agent_report.py results/reference/20261221T081322Z
```

The last command rebuilds [the dashboard data](agents.json) from [the published captures](runs.json). For new measurements, use a new report directory with the corresponding run IDs.
