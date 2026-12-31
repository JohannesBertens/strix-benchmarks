# GPU-only checkpoint runs

Use the repository root and the existing Python environments. Place each pinned
Hugging Face snapshot in `~/models/halogen/<pack>`, retaining its tokenizer,
checkpoint, draft head, lookup table and any DFlash2 weights. See `PACKS` and
`IMAGE` in checkpoints.py for immutable revisions. Use an idle GPU and port 18088.
The launcher disables prompt caching. Keep the 27B and Qwen4 measurements separate.

```bash
runner=(.venv/bin/python scripts/halogen/checkpoints.py)
"${runner[@]}" ht5 mtp speed --plan
for mode in mtp dflash2 ar; do
  "${runner[@]}" ht5 "$mode" speed --short || break
  "${runner[@]}" ht5 "$mode" speed || break
  "${runner[@]}" ht5 "$mode" waves || break
done
"${runner[@]}" ht5 ar kld
"${runner[@]}" dense mtp speed --short
"${runner[@]}" dense mtp speed
"${runner[@]}" dense mtp waves
```

Each real phase emits a new results directory. A plan starts no server and writes no capture. A short screen is excluded from
rankings. Full speed uses three launches, six prompts and 128 generated tokens
per request. Independent waves offer two, four and eight clients. Inspect
`min_peak_overlap` and the cache counters in scores.jsonl. Preserve failed
captures and rerun only their phase. Compare speculative output with the same
build and pack in AR mode. The shared Qwen4 v2 teacher covers 10,240 positions.
Its score belongs to the target, independent of the draft algorithm.
The dense checkpoint needs a separate teacher.

## Matching captures for the December releases

Use the builds and staging instructions in
[the release report](../../results/reference/20261230T201942Z/report.md).
The [integrated manifest](../../results/reference/20261231T131314Z/runs.json)
identifies the later captures. Use `HALOGEN_MODELS` only for a single pack
override. Otherwise leave it unset when switching between HT4, HT5 and 27B.
For an alternate Qwen4 EXL3 location, set `CRUCIBLE_MODEL` to the complete
checkpoint directory. The DFlash2 head still resolves under `MODELS`.
Prepare the native binaries below before running KLD. Run only the required
phases. Append `--plan` to a launcher to inspect its configuration.

```bash
image=ghcr.io/peonist-ai/halogen-flash-server@sha256:b67fcd841c17e2a478eb76b1baaeae462038b9cdfe24087d14164196f2713f87
VERSION=0.27.0 HALOGEN_IMAGE="$image" HALOGEN_DF2_FILE=none MODE=mtp WAVE_MAX=16 SLOTS=16 scripts/halogen/benchmark.sh waves
VERSION=0.27.0 HALOGEN_IMAGE="$image" MODE=ar KLD_VERSION=v2 scripts/halogen/benchmark.sh kld
MUSE_OSMOS_VERSION=0.39.1 MUSE_SDK=1 scripts/muse/benchmark.sh libosmos waves
export CRUCIBLE_BIN=$PWD/.cache/crucible-v0.63.0
for mode in ar dflash2; do
  VERSION=0.63.0 MODE="$mode" scripts/crucible/benchmark.sh waves
done
VERSION=0.63.0 MODE=ar KLD_VERSION=v2 scripts/crucible/benchmark.sh kld
# Nano needs its own source shards, native teacher and probe.
NEMO_CRUCIBLE_VERSION=0.63.0 scripts/crucible/benchmark.sh kld --nemo crucible
```

Build the Crucible Qwen4 CLI with `make qwen4-engine` at the pinned release.
Copy build/engine/crucible-qwen4 into CRUCIBLE_BIN. Build the Nano probe
against that checkout with `scripts/nemochonk/kld/build-crucible-0630.sh`. It writes
`.cache/nano-kld/crucible-0630`. Retain the original binary for older runs.

See [Nano probe setup](../nemochonk/kld/README.md#crucible-0630) for the
source checkout and native reference. To verify the existing dashboard
snapshot without rewriting published evidence, run from the project root.

```bash
original=results/reference/20261231T131314Z
folder=$(mktemp -d)
cp "$original/runs.json" "$folder/"
.venv/bin/python scripts/common/refresh.py "$folder" && cmp "$original/refresh.json" "$folder/refresh.json"
```

For future updates copy runs.json to a new timestamped folder and select
completed run IDs. Add a Qwen4 entry's `waves`, target `kld` and matching
`ar` speed run when available. Missing phases stay empty. Replace prior
builds in the main rankings and charts and retain their original evidence.
