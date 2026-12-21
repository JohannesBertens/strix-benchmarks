# Halogen HT4 on Strix Halo · 21 December 2026

[Halogen 0.23.11](https://github.com/peonist-ai/halogen-flash-server/blob/v0.23.11/CHANGELOG.md) was the latest release checked. **Try MTP first.** It led on single-request decode, long continuations, 16 independent clients and four-agent wall time. Mixed drafting had a small lead on the matched short control. The agent and 16-client tests each used one launch per mode.

## Throughput

All rates are tokens/s. The single-request columns show the median of six prompt medians over three fresh launches. The remaining columns measure end-to-end throughput including prefill.

| HT4 mode | Decode | Prefill | C8 matched short | C8 long | C8 original | C16 independent |
|---|---:|---:|---:|---:|---:|---:|
| AR | 69.3 | 4,372 | 175.3 | 121.3 | 173.8 | 210.9 |
| MTP | 134.7 | 4,151 | 260.1 | 153.9 | 224.0 | 255.1 |
| Mixed | 130.6 | 4,240 | 261.9 | 118.9 | 222.9 | 230.6 |

All 54 speed requests produced 128 tokens with zero reported cache reuse. Both drafting profiles matched all 18 paired AR completions after tokenization. Mixed uses the DFlash2 mixed drafter with the v2 MTP head available. AR requests explicitly disable drafting.

The C8 columns are medians across three launches each. Matched short uses 3,182 input and 512 output tokens. Long uses 32,768 and 2,048 at the same continuation points. The original prompts allow early stops. Every repeated workload reached 2/2, 4/4 and 8/8 simultaneous streams. All three independent sweeps also reached 16/16. See [the full measurements](ht4.json) for ranges, latency and overlap.

## Four agents with eight turns each

| Mode | Wall (s) | First token p50 / p95 / p99 (s) | Output | Follow-ups with reuse |
|---|---:|---|---:|---:|
| AR | 86.47 | 0.41 / 4.77 / 7.81 | 7,379 | 27/28 |
| MTP | 62.59 | 0.43 / 4.80 / 8.46 | 7,229 | 28/28 |
| Mixed | 64.09 | 0.41 / 4.75 / 8.34 | 7,229 | 28/28 |

All modes reached 4/4 overlap on the [same seeded native workload](../20261221T081322Z/report.md), with stop ID 1 and simulated tool waits. With 32 turns p99 is the slowest turn. MTP and mixed matched all 32 reply hashes. Both matched AR on 28 turns. Each lane keeps its own history, so a single early difference can affect later turns. Output lengths differ.

## KLD v2

The [December 21 HT4 target capture](../../halogen/20261221T081430.759142Z/kld/scores.json) used the same 0.23.11 image and checkpoint. All three modes use this AR target score. KL was **0.066770 nats** and top-1 agreement with BF16 was **89.39%**. All 10,240 positions across 20 windows matched with zero errors. Drafted response agreement is checked separately above.

## Reproduction

Follow the [engine prerequisites](../../../README.md) and [agent setup and image digest](../20261221T081322Z/report.md). From the repository root, recompute the published comparison from [the capture IDs](runs.json) with the following command.

```bash
.venv/bin/python scripts/common/ht4_report.py results/reference/20261221T104400Z
```

For a new series choose a fresh log directory. The refresh script captures 35 runs. This publication reused the completed mixed agent and KLD runs from earlier the same day. To replace either, run its command below and pass its new timestamp to the report script.

```bash
HT4_LOGS=.cache/ht4-new scripts/halogen/refresh.sh
MODE=ar KLD_VERSION=v2 scripts/halogen/benchmark.sh kld
MODE=mtp HALOGEN_DF2_FILE="$PWD/.cache/screen/qwen4-35b-a3b-dflash2-mixed.hgn" scripts/halogen/benchmark.sh agents
.venv/bin/python scripts/common/ht4_report.py results/reference/NEW-SERIES \
  --logs .cache/ht4-new --kld 20261221T081430.759142Z --mixed-agents 20261221T081322.503838Z
```

For a failed phase, preserve the original capture and log. Set ONLY to the printed phase name and HT4_LOGS to a fresh directory to rerun that phase. Use the successful IDs in a new runs.json. The report validates versions, coverage, prompt sizes, hashes, overlap and launch counts.
