# Strix Halo GPU release checks, 30–31 December 2026

Speed uses the median of six case medians over three launches. Each case generated 128 tokens. Every retained speed sample and concurrency request reported zero cached tokens. USB staging ran in parallel with the DeepSeek and Muse suites. Historical comparisons span boots and software environments.

## DeepSeek V4.1 Flash 1214

[HTR 0.0.7](../../deepseek-1214/htr-155/20261230T202056.227836Z/speed/speed.jsonl) with the 1.55 bpw pack, DSpark-5 and Engram reached **46.14 decode and 724.48 prefill tok/s**. The [0.0.6 baseline](../../deepseek-1214/speed.json) was 42.97 and 687.98. No new DeepSeek KLD was measured.

Each cell shows aggregate decode tok/s and the minimum observed peak overlap across waves. These are one-launch checks per workload. The server had four slots.

| Offered requests | [Short](../../deepseek-1214/htr-155/20261230T205041.357895Z/waves/scores.jsonl) | [Matched](../../deepseek-1214/htr-155/20261230T230009.842918Z/waves/scores.jsonl) | [Chat](../../deepseek-1214/htr-155/20261230T230528.618581Z/waves/scores.jsonl) | [32K](../../deepseek-1214/htr-155/20261230T231101.136520Z/waves/scores.jsonl) |
|---:|---:|---:|---:|---:|
| 2 | 57.92 / 1 | 55.74 / 1 | 50.92 / 1 | 59.26 / 1 |
| 4 | 80.46 / 4 | 98.87 / 4 | 82.83 / 4 | 43.96 / 2 |
| 8 | 59.57 / 4 | 64.34 / 4 | 58.16 / 4 | 31.25 / 4 |
| 16 | 50.92 / 4 | — | — | — |

### Separate functional checks with 1 GiB prefix cache

[0.0.6](../../deepseek-1214/htr-155/20261230T234418.439927Z/vision/requests.jsonl) reused 1,408 of 1,754 text tokens. [0.0.7](../../deepseek-1214/htr-155/20261230T234534.760385Z/vision/requests.jsonl) reused 1,536. Both correctly identified Calculator and Chess. Only 0.0.7 reported reuse on repeated 1,333-token image prompts, 1,152 tokens each. Changing the image returned to zero reuse. [Short image prompts](../../deepseek-1214/htr-155/20261230T204933.938544Z/vision/requests.jsonl) showed zero reuse at 202 tokens. None of these requests enter speed measurements.

## Muse-Glimmer 1.5

Same INT4 target and DFlash2 weights. Speed links point to cold captures. KL links cover the 10,240 teacher positions over 20 BF16 windows. Both updated builds had 22 confident flips out of 4,856, unchanged from baseline.

| libosmos | Decode tok/s | Prefill tok/s | KL nats | Top-1 agreement |
|---|---:|---:|---:|---:|
| [0.34.3](../../muse-glimmer-1.5/libosmos/20261223T001558.510839Z/speed/speed.jsonl) | 106.08 | 533.86 | [0.05820](../../muse-glimmer-1.5/libosmos/20261222T230250.890609Z/kld/scores.json) | 90.63% |
| [0.39.1 Fedora clang 20](../../muse-glimmer-1.5/libosmos/20261230T210207.513379Z/speed/speed.jsonl) | 12.30 | 448.70 | [0.05513](../../muse-glimmer-1.5/libosmos/20261230T215035.820400Z/kld/scores.json) | 90.93% |
| [0.39.1 ROCm SDK clang 23](../../muse-glimmer-1.5/libosmos/20261230T215507.247578Z/speed/speed.jsonl) | 116.48 | 578.10 | [0.05513](../../muse-glimmer-1.5/libosmos/20261230T223038.695564Z/kld/scores.json) | 90.93% |

Prefer the SDK build. The Fedora build accepted only 0–1% of proposed tokens on the two short prompts. The build comparison does not isolate a particular compiler bug. The [initial screen](../../muse-glimmer-1.5/libosmos/20261230T205905.786652Z/run.json) was rejected for reuse. Disabling both prompt caching and retained slots resolved the cache issue.

The SDK build [identified both icons](../../muse-glimmer-1.5/libosmos/20261230T223202.164562Z/vision/requests.jsonl) twice. [Bounded Tool Eval](../../muse-glimmer-1.5/libosmos/20261230T223256.945872Z/tools/scenarios.jsonl) scored 91/100 over 109 scenarios, including 59 full passes out of 69 standard and 37 out of 40 Hard Mode. TC-34 and TC-108 triggered forbidden-action warnings in the simulated environment. The [prior run](../../muse-glimmer-1.5/libosmos/20261226T083747.530285Z/tools/scenarios.jsonl) scored 94 with two exclusions and zero warnings. Recheck these failures before switching tool-serving defaults.

## Qwen4 35B A3B

| Build | Decode tok/s | Prefill tok/s |
|---|---:|---:|
| [Halogen 0.23.11 HT4 MTP](../../halogen/20261230T093742.867359Z/speed/summary.json) | 128.33 | 3,673.42 |
| [Halogen 0.27.0 HT4 MTP](../../halogen/20261231T011529.987163Z/speed/summary.json) | 112.53 | 4,416.28 |
| [Crucible 0.63.0 EXL3 4.0 bpw AR](../../crucible/20261231T022905.221297Z/speed/summary.json) | 74.85 | 4,283.90 |
| [Crucible 0.63.0 EXL3 4.0 bpw DFlash2](../../crucible/20261231T023517.130144Z/speed/summary.json) | 140.31 | 4,218.24 |

Halogen improved median decode on five fixtures. Code at 128K fell from 160.85 to 121.84 tok/s and changed which values straddle the median. All 18 completions differed across versions, so acceptance rates and output content may affect this comparison.

Crucible's [paired comparison](parity.jsonl) found 6/18 exact matches, all three repeats of prose at 32K and 128K. The common token prefixes on 4K prose and 4K, 32K and 128K code measured 20, 38, 23 and 21 respectively. All four differences repeated across all three launches. Each mode produced stable text within a fixture. Exactness compares the returned strings, and prefix counts use the project tokenizer on those strings. Each retokenized output had 128 tokens. DFlash2 increased decode by 87.5% but did not preserve greedy output. This comparison alone cannot establish which completion is better.

Both retained Crucible runs used the same internal SSD copy, request-level cache bypass and no session replay, lookup or host snapshots. Server logs confirmed bypass and zero reuse on all 42 requests including warm-ups. A previous attempt with automatic cache handling reused 16,384 and 32,768 tokens. A USB-backed attempt encountered page eviction. Both attempts and the unsuccessful startup screens are excluded.

### Reproduce the speed comparisons

Use the model locations in the repository setup instructions. Place the verified EXL3 checkpoint and NemoChonk source on fast local storage for each run. Keep the Qwen4 DFlash2 draft under the normal model root. The Halogen image digest for 0.27.0 was `sha256:b67fcd841c17e2a478eb76b1baaeae462038b9cdfe24087d14164196f2713f87`. The [Crucible release](https://github.com/jaedync/crucible-strix-halo/releases/tag/v0.63.0) is commit `986eb9d1169e7678dc3c3526ae8622f01deb7b13`.

```bash
VERSION=0.27.0 MODE=mtp HALOGEN_DF2_FILE=none \
  HALOGEN_IMAGE=ghcr.io/peonist-ai/halogen-flash-server@sha256:b67fcd841c17e2a478eb76b1baaeae462038b9cdfe24087d14164196f2713f87 \
  scripts/halogen/benchmark.sh speed
export CRUCIBLE_BIN="$PWD/.cache/crucible-v0.63.0"
(
  set -e
  mkdir -p "$CRUCIBLE_BIN/lib"
  cd "$CRUCIBLE_BIN"
  file=crucible-v0.63.0-linux-x86_64-gfx1151.tar.gz
  curl -fLO "https://github.com/jaedync/crucible-strix-halo/releases/download/v0.63.0/$file"
  echo "a406c15fed4b1d998158a4a860d9ac29f17b4fb0180d2f3b0b5adabc2867ce4a  $file" | sha256sum -c -
  tar xzf "$file" crucible libcrucible_qwen4.so libcrucible_nemochonk.so manifest.json
  (cd lib && ln -sfn ../libcrucible_*.so .)
)
for mode in ar dflash2; do
  VERSION=0.63.0 MODE=$mode scripts/crucible/benchmark.sh speed
done
.venv/bin/python scripts/crucible/parity.py results/crucible/20261231T022905.221297Z results/crucible/20261231T023517.130144Z
for phase in speed waves; do
  NEMO_CRUCIBLE_VERSION=0.63.0 scripts/crucible/benchmark.sh "$phase" --nemo crucible
  scripts/loom/benchmark.sh "$phase" --nemo loom-q4
done
```

Replace the example parity directories with the new AR and DFlash2 captures. Add `--short` to a speed command to screen only the two short prompts. No new Qwen4 or NemoChonk KLD measurement was included.

## NemoChonk Nano 95B A7B Preview

| Engine and quant | Decode tok/s | Prefill tok/s | C2 decode tok/s | C4 decode tok/s | C4 end-to-end tok/s |
|---|---:|---:|---:|---:|---:|
| [Crucible 0.63.0, 4.41 bpw](../../nemochonk/crucible/20261231T031154.601466Z/speed/summary.json) | 80.94 | 2,924.63 | [110.40](../../nemochonk/crucible/20261231T032000.396107Z/waves/scores.jsonl) | 128.67 | 121.17 |
| [Loom 0.3.0, UD-Q4_K_XL](../../nemochonk/loom-q4/20261231T020730.516094Z/speed/summary.json) | 69.89 | 2,804.79 | [106.00](../../nemochonk/loom-q4/20261231T021544.645159Z/waves/scores.jsonl) | 124.44 | 110.44 |

Crucible led by 15.8% for single-request decode and 4.3% for prefill. Both engines sustained two and four overlapping requests, respectively, in every wave. Each concurrency capture used one launch with 16 requests. The two configurations use different quantizations, so this is a comparison of deployable configurations. Crucible served the standard model ID. Its additional prime alias was unused. The complete input was prefilled on every turn, including warm-ups. The engine can continue from its own reasoning state within the same request when closing the reasoning section. That continuation does not reuse any earlier request.
