# NemoChonk Nano Preview

The published speed table uses the full six-prompt suite. All eight profiles use MTP, greedy chat and low reasoning effort. These are separate from the Qwen4 rankings. The original Loom Q4 and Q8 packages use the same chat-1m preset with four rows. FAF uses its Mistral 5 template and four slots with disk prompt caching disabled. FAF uses an explicit 1,024-token thinking budget so its automatic answer reservation cannot consume the 16-token warm-up. The outer generation limits remain 16 for warm-up, 128 for speed, 512 for waves and 1,024 for tasks. Serving is local on port 18088. Check GPU users, free unified memory and the port before each launch.

## Crucible 0.63.0

The [December 31 manifest](../../results/reference/20261231T124700Z/runs.json) includes the refreshed Crucible and Loom Q4 speed and concurrency runs. The installation instructions below also cover historical 0.51.2. For 0.63.0, use the [pinned release binaries](../../results/reference/20261230T201942Z/report.md) and set both the binary location and Nano version. The model root must contain `nemochonk/source` with the original shards. Check the actual files even if the directory exists.

```bash
(
  export CRUCIBLE_BIN="$PWD/.cache/crucible-v0.63.0" NEMO_CRUCIBLE_VERSION=0.63.0
  scripts/crucible/benchmark.sh speed --nemo crucible --short --plan
  scripts/crucible/benchmark.sh waves --nemo crucible --plan
)
```

Remove `--plan` for an authorized run and omit `--short` for full speed. Use the [matching native probe](kld/README.md#crucible-0630) for KLD. The common driver sets Nano speed and waves to MTP and KLD to AR.

## Prepare

Keep the original shards, both Loom packages and FAF files outside Git. Allow about 300 GiB plus download cache. Use hrx-loom[hf] 0.3.0, Hugging Face CLI, Podman and a Python 3.11+ interpreter with CPU torch and numpy for conversion. Review the [original license](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview/blob/main/LICENSE.md). Start with an empty model directory. The [Q8 package](https://huggingface.co/loom-fun/NemoChonk-Nano-95B-A7B-Preview-safetensors-loom/tree/da6e279a82c9b6f36ae87474efaf67431e34408b) verifies all four original shards before converting the dense projections and repacking MXFP4 experts. Keep the [Q4](https://huggingface.co/loom-fun/NemoChonk-Nano-95B-A7B-Preview-loom/tree/10f5c6f8388c971c16585e8dea07d9e18f30bb04) fetch lock. The [FAF config](https://github.com/Cheblan/faf/blob/2.1.1/deploy/faf-server.mistral5-nano.conf) selects the [near-native pack](https://huggingface.co/Cheblan/NemoChonk-Nano-95B-A7B-Preview-faf/tree/8e3d5511c14459b3220b456970f7813567ef5123) here.

```bash
set -euo pipefail
root=${MODELS:-$HOME/models}/nemochonk
name=NemoChonk-Nano-95B-A7B-Preview
hf download "loom-fun/$name-safetensors-loom" --revision da6e279a82c9b6f36ae87474efaf67431e34408b --local-dir "$root/loom-q8"
hf download "mistralai/$name" --revision 9cd610c3f4de49ebdaed5ca745acee74757713d6 --include 'consolidated-*-of-00004.safetensors' --local-dir "$root/source"
.cache/kld-env/bin/python "$root/loom-q8/convert.py" "$root/source"
hf download "Cheblan/$name-faf" weights_near_native.faf tekken.json --revision 8e3d5511c14459b3220b456970f7813567ef5123 --local-dir "$root/faf"
echo "a64ebc695b49a2d37a45ff201d07242a3a2eb77383abdb3e809f41dc44c44450  $root/faf/weights_near_native.faf" | sha256sum -c -
loom-fetch "huggingface:loom-fun/$name-loom:chat-1m@10f5c6f8388c971c16585e8dea07d9e18f30bb04" --output="$root/loom-q4"
```

### Gufo, Crucible and libosmos

Use the original Nano Preview model throughout. Gufo 0.44.0 shares the two Unsloth target shards and Q8 MTP sidecar already installed with Loom Q4. Crucible 0.51.2 packs the original Mistral shards into its default 4.41 bpw representation during loading. Libosmos 0.35.5 uses the pinned four-shard GGUF and Q8 dense overlay with inline MTP. Its loader retains 154 projection tensors at base precision. Reserve about 100 GiB beyond the existing profiles and reference for the libosmos files, builds and three full logit captures.

```bash
set -euo pipefail
root=${MODELS:-$HOME/models}/nemochonk
hf download mistralai/NemoChonk-Nano-95B-A7B-Preview params.json tekken.json consolidated.safetensors.index.json \
  --revision 9cd610c3f4de49ebdaed5ca745acee74757713d6 --local-dir "$root/source"
podman pull ghcr.io/gufo-org/toolboxes/gufo-runtime:0.44.0
bash scripts/crucible/install.sh
(cd .cache/crucible-v0.51.2 && tar xzf crucible-v0.51.2-linux-x86_64-gfx1151.tar.gz libcrucible_nemochonk.so && ln -sfn ../libcrucible_nemochonk.so lib/libcrucible_nemochonk.so)
VERSION=0.35.5 bash scripts/libosmos/build.sh
(cd .cache/libosmos-0355 && python3 tools/install/osmos_install.py nemochonk-nano --q8-dense --models "$root/libosmos" --no-build --yes)
```

All three serve four slots with 262,144 configured context tokens. Gufo disables its RAM cache, Crucible sets the conversation cache to zero and libosmos disables retained slots. Each speed response must explicitly report zero cached tokens. The published figures include engine-specific packing, templates and runtime behavior.

## Measure

```bash
for profile in loom-q8 faf loom-q4; do
  engine=loom
  if [[ $profile == faf ]]; then engine=fastasfuck; fi
  scripts/$engine/benchmark.sh speed --nemo "$profile"
done

# First check the two short prompts. Prepare the native probes below before kld.
scripts/nemochonk/suite.sh {crucible,gufo,libosmos}:screen
scripts/nemochonk/suite.sh {crucible,gufo,libosmos}:{speed,waves,tasks,kld}
```

Run from the repository root with `set -e`. Append `--plan` to preview launches. Use `--short` only for a one-launch 4K screen. Run `waves` and `tasks` separately with the same profile when those measurements need refreshing.

Each full speed phase launches three fresh servers. Each launch warms up once, then runs the prose and code fixtures at 4K, 32K and 128K in that order. For Loom Q4 and Q8, `start.sh` builds a disposable `speed/run-N/package/model.json` with `prefix_cache_capacity=0` and `session_cache_capacity=0` on the chat-1m preset. It links the tokenizer, programs and parameters without editing the installed package. The copies stay local. FAF 2.1.1 keeps a GPU prefix index even with disk caching off. Its [prefill loop](https://github.com/Cheblan/faf/blob/2.1.1/serve/engine.cpp#L1497-L1498) publishes page-aligned chunks. The speed launcher uses `--chunk 8191` to avoid those boundaries on these six prompts. The default 8,192-token chunks reused 16,384 prose tokens and 24,576 code tokens on the two longest requests. The waves and tasks phases keep their original settings. Check setup with `.venv/bin/python scripts/common/verify.py`.

All 18 timed requests must report zero cached tokens and exactly 128 generated tokens. The exporter checks prompt hashes, input counts, launch order and ranges against the raw responses. For each metric the dashboard shows the median of three launches per prompt, then the median of the six prompt medians.

Preserve failures and retry individual phases. Each run goes to `results/nemochonk/<profile>/<UTC timestamp>/`. The client checks the advertised ID and sends it in each request. The profile and pinned package revision distinguish the Loom conversions even though they advertise the same upstream model.

- Speed uses the original user text with Qwen chat markers removed. Fixture names describe Qwen sizes. Use the actual prompt counts, prompt hashes and client streaming timings in speed.jsonl. A missing cache count disqualifies a Nano speed run.
- Waves use the four original message bodies with lane prefixes and 512-token caps. Inspect min_peak_overlap and cache reporting in scores.jsonl. No Qwen tokenizer or token counts apply.
- Tasks use the twelve frozen questions in data/nemochonk/tasks.json. Only a stopped answer matching after outer whitespace removal passes. This tests instruction following and basic correctness. A tie is inconclusive.
- KLD uses the [native Nano reference](kld/README.md) and 10,240 held-out positions per pack. Compare KL only within one model and protocol.

For the dashboard, pass completed speed and KLD directories for all eight profiles plus waves and tasks directories for the six original profiles to `.venv/bin/python scripts/nemochonk/export.py --dashboard --output ../jreb-web-apps/apps/strix-halo-status/src/nemochonk.json RUN_DIR ...`. The export excludes host paths, logs and response text. Run the site tests and build before publishing.

## Ciru MASTERCLASS and CROWN speed profiles

Ciru publishes these under Mistral 5 Nano. The [MASTERCLASS](https://huggingface.co/ciruai/Mistral-5-Nano-95B-A7B-Ciru-MASTERCLASS/tree/0183f980622f8db3940572bc015f226555812320) and [CROWN](https://huggingface.co/ciruai/Mistral-5-Nano-95B-A7B-Ciru-CROWN/tree/ab41654ce6319ac88e3bea49949cfce7f084a76a) manifests identify the same NemoChonk Preview source. Both use native MXFP4 experts. MASTERCLASS uses G4/G6U dense weights and CROWN uses G7U. Each pack is roughly 55 GiB. Keep them outside Git. The identical experts, vision, base and proposal files can share storage after checksum verification.

From the project root, download the pinned releases and install their common runtime separately from stock Loom.

```bash
set -euo pipefail
root=${MODELS:-$HOME/models}/nemochonk
hf download ciruai/Mistral-5-Nano-95B-A7B-Ciru-MASTERCLASS --revision 0183f980622f8db3940572bc015f226555812320 --local-dir "$root/ciru-masterclass"
hf download ciruai/Mistral-5-Nano-95B-A7B-Ciru-CROWN --revision ab41654ce6319ac88e3bea49949cfce7f084a76a --local-dir "$root/ciru-crown"
(cd "$root/ciru-masterclass/engine" && sha256sum -c SHA256SUMS)
uv venv --python 3.12 .cache/loom-ciru5
uv pip install --python .cache/loom-ciru5/bin/python --no-deps "$root"/ciru-masterclass/engine/hrx_loom-0.3.0+ciru.5-*.whl
.cache/loom-ciru5/bin/loom-serve --version
scripts/loom/benchmark.sh speed --nemo ciru-masterclass --plan
scripts/loom/benchmark.sh speed --nemo ciru-crown --plan
```

With a reserved idle GPU and free port 18088, run each profile separately.

```bash
scripts/loom/benchmark.sh speed --nemo ciru-masterclass
scripts/loom/benchmark.sh speed --nemo ciru-crown
```

The two profiles support speed and [offline KLD](kld/README.md#ciru-targets). Speed runs use Ciru's respective dsa-mtp2-1m-c8 presets with eight configured rows and one request in flight. A temporary package checks the origin and advertised pack name, aliases the served ID to the common NemoChonk ID and disables prefix and session caches. The driver requires 128 generated tokens and zero reported cached tokens on each measured request. Find the 18 samples and six medians under results/nemochonk/<profile>/<UTC>/speed/. The speed phase does not measure KLD or concurrent waves.
