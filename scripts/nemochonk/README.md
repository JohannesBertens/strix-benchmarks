# NemoChonk Nano Preview

The published speed table uses the full six-prompt suite. The three targets use MTP, greedy chat and low reasoning effort. These are separate from the Qwen4 rankings. The Loom packages use the same chat-1m preset with four rows. FAF uses its Mistral 5 template and four slots with disk prompt caching disabled. FAF uses an explicit 1,024-token thinking budget so its automatic answer reservation cannot consume the 16-token warm-up. The outer generation limits remain 16 for warm-up, 128 for speed, 512 for waves and 1,024 for tasks. Serving is local on port 18088. Check GPU users, free unified memory and the port before each launch.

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

## Measure

```bash
for profile in loom-q8 faf loom-q4; do
  engine=loom
  if [[ $profile == faf ]]; then engine=fastasfuck; fi
  scripts/$engine/benchmark.sh speed --nemo "$profile"
done
```

Run from the repository root with `set -e`. Append `--plan` to preview launches. Use `--short` only for a one-launch 4K screen. Run `waves` and `tasks` separately with the same profile when those measurements need refreshing.

Each full speed phase launches three fresh servers. Each launch warms up once, then runs the prose and code fixtures at 4K, 32K and 128K in that order. For both Loom profiles, `start.sh` builds a disposable `speed/run-N/package/model.json` with `prefix_cache_capacity=0` and `session_cache_capacity=0` on the chat-1m preset. It links the tokenizer, programs and parameters without editing the installed package. The copies stay local. FAF 2.1.1 keeps a GPU prefix index even with disk caching off. Its [prefill loop](https://github.com/Cheblan/faf/blob/2.1.1/serve/engine.cpp#L1497-L1498) publishes page-aligned chunks. The speed launcher uses `--chunk 8191` to avoid those boundaries on these six prompts. The default 8,192-token chunks reused 16,384 prose tokens and 24,576 code tokens on the two longest requests. The waves and tasks phases keep their original settings. Check setup with `.venv/bin/python scripts/common/verify.py`.

All 18 timed requests must report zero cached tokens and exactly 128 generated tokens. The exporter checks prompt hashes, input counts, launch order and ranges against the raw responses. For each metric the dashboard shows the median of three launches per prompt, then the median of the six prompt medians.

Preserve failures and retry individual phases. Each run goes to `results/nemochonk/<profile>/<UTC timestamp>/`. The client checks the advertised ID and sends it in each request. The profile and pinned package revision distinguish the two Loom conversions even though both advertise the same upstream model.

- Speed uses the original user text with Qwen chat markers removed. Fixture names describe Qwen sizes. Use the actual prompt counts, prompt hashes and client streaming timings in speed.jsonl. A missing cache count disqualifies a Nano speed run.
- Waves use the four original message bodies with lane prefixes and 512-token caps. Inspect min_peak_overlap and cache reporting in scores.jsonl. No Qwen tokenizer or token counts apply.
- Tasks use the twelve frozen questions in data/nemochonk/tasks.json. Only a stopped answer matching after outer whitespace removal passes. This tests instruction following and basic correctness. A tie is inconclusive.
- KLD coverage is zero. A valid comparison needs a fresh teacher with the original BF16 body and MXFP4 experts, matched Tekken IDs, vocabulary, positions and student logits for each pack. [FAF's held-out study](https://github.com/Cheblan/faf/blob/2.1.1/docs/WEIGHTS_MISTRAL5_NANO.md) compares its own two packs. Its figures cannot measure the Loom Q4 penalty.

For the dashboard, pass explicit completed full speed, waves and tasks directories to `.venv/bin/python scripts/nemochonk/export.py --output ../jreb-web-apps/apps/strix-halo-status/src/nemochonk.json RUN_DIR ...`. The export excludes host paths, logs and response text. Run the site tests and build before publishing.
