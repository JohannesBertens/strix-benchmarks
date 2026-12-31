# NemoChonk next-token divergence

The teacher runs Mistral's original Nano Preview tensors through a pinned llama.cpp HIP build. The converter repacks the native MXFP4 experts, keeps BF16 dense weights with FP32 exceptions and omits the draft network. The loaded GGUF has 56 MXFP4, 394 BF16 and 598 FP32 tensors. This is a runtime-specific numerical reference. Kernel arithmetic and the conversion can contribute to the measured gap.

## Reproduce

Start with the [installed profiles](../README.md) and their verified source shards. Allow an additional 55 GiB for GGUF and 70 GiB for the seven raw captures. Use Python 3.12 with CPU torch 2.15.0, numpy 2.5.5, tokenizers 0.23.3, transformers 5.27.1, safetensors 0.8.0 and the pinned converter's Python dependencies. Run from the repository root on an idle Strix Halo. The build script pins llama.cpp, FAF and the Gufo embed headers. Gufo's 0.42.0 container supplies the Loom embed library.

```bash
set -euo pipefail
root=${MODELS:-$HOME/models}/nemochonk
k=scripts/nemochonk/kld
d=.cache/nano-kld
py=.cache/kld-env/bin/python
bash "$k/setup.sh"
hf download mistralai/NemoChonk-Nano-95B-A7B-Preview params.json tekken.json \
  --revision 9cd610c3f4de49ebdaed5ca745acee74757713d6 --local-dir "$root/source"
uv pip install --python "$py" --target .cache/nano-deps mistral-common==2.0.0rc1
export PYTHONPATH=$PWD/.cache/nano-deps
"$py" "$k/fixtures.py" "$root" | cmp - data/nemochonk/quality-v2.jsonl
OMP_NUM_THREADS=4 "$py" .cache/nano-llama/convert_hf_to_gguf.py "$root/source" \
  --mistral-format --outtype bf16 --no-nextn --outfile "$root/native.gguf"
unset PYTHONPATH
"$py" "$k/test_score.py"
"$py" "$k/verify.py"
bash "$k/reference.sh" "$d/ref" teacher repeat chunk batch
"$py" "$k/freeze.py" "$d/ref" "$d/check"
cmp "$d/check/manifest.json" data/nemochonk/native-v2/manifest.json
```

The baseline and independent repeat each use one unchunked sequence per window. The chunk control uses 128 tokens per forward pass. The batch control duplicates the sequence into two independent slots and reads slot zero. KV is FP32 and flash attention is disabled. A reference mismatch requires investigation before comparing students. Preserve failures and use a new directory for the affected control. The local raw teacher stays in `.cache/nano-kld/ref/teacher`. Each window file is a little-endian 512 × 262144 FP32 matrix in fixture order. The public compressed subset supports auditing the top-200 partition. Full KL requires the complete raw teacher.

With a verified teacher, rerun any profile independently.

```bash
scripts/loom/benchmark.sh kld --nemo loom-q8
scripts/fastasfuck/benchmark.sh kld --nemo faf
scripts/loom/benchmark.sh kld --nemo loom-q4
```

Each run records profile, revision, weight and reference hashes, window metrics and aggregate scores in `results/nemochonk/<profile>/<UTC stamp>/`. Raw student matrices and launch logs stay local. The offline probes use one active sequence and disable speculation. FAF uses BF16 activations, Q8 KV, fast attention and half-U GDP. Loom uses a temporary copy with session and prefix caches disabled. It consumes each gold prefix incrementally, bypasses the approximate candidate screen and exports all Q8 head logits. Argmax must match the greedy sampler. These scores describe target distributions before chat sampling. They include backend and execution differences, so they cannot isolate the effect of weight precision alone.

## Additional engine probes

Use the [Nano installation steps](../README.md) first. Use the same HIP development image and Rust toolchain as the Qwen Gufo probe. The Gufo build uses an isolated archive of the release sources. Override `GUFO_BUILD_IMAGE` if needed.

```bash
git clone --branch v0.44.0 --depth 1 https://github.com/gufo-org/gufo .cache/gufo-0.44.0
bash scripts/nemochonk/kld/build-gufo.sh
bash scripts/nemochonk/kld/build-extra.sh
scripts/nemochonk/suite.sh gufo:kld crucible:kld libosmos:kld
```

Gufo reads all rows from its native prefill and selects the row before each target. Crucible advances the packed network through each successive gold prefix with Target and Commit. Libosmos loads the same Q8 overlay as the server and requests the selected logits from the Mistral 5 forward pass with MTP disabled. Each probe writes exactly 512 rows of 262,144 FP32 logits per window to the shared scorer. The Gufo target uses the Loom Q4 lock. The other targets use [pinned weight hashes](packs.json).

## Crucible 0.63.0

Use the native teacher and fixture checks above. The version-specific probe is built separately from the older `build-extra.sh` probe. It compiles the release's DFlash2 kernels in a separate translation unit with distinct names for two shared header kernels. The target runs in AR mode. The script checks the exact source revision and uses `ROCM_PATH` or `$HOME/rocm/rocm`.

```bash
# Clone only if the checkout is missing.
src=.cache/crucible-v0.63.0/src
if [ ! -d "$src" ]; then
  git clone --depth 1 --branch v0.63.0 https://github.com/jaedync/crucible-strix-halo.git "$src"
fi
scripts/nemochonk/kld/build-crucible-0630.sh
NEMO_CRUCIBLE_VERSION=0.63.0 scripts/crucible/benchmark.sh kld --nemo crucible --plan
```

For a real run, confirm that `.cache/nano-kld/crucible-0630` is executable, the 20 teacher files are available under `.cache/nano-kld/ref/teacher` and `$MODELS/nemochonk/source` contains the verified shards. The default `MODELS` is `$HOME/models`. Omit `--plan` only on an authorized idle GPU. Allow 10 GiB of student rows plus overhead. `NANO_KLD_SCRATCH` can move these rows to another filesystem. Keep them out of Git. Require `nano-native-v2`, all 20 windows of 512 positions, and matching weight hashes in `kld/provenance.json`. Use the reported full and top-200 plus tail KL as separate metrics.

## Metric

Reconstruct the same 20 WikiText windows as Qwen4 from prompt plus continuation. Encode with original Tekken without special tokens, verifying round trips through both Loom tokenizers. The FAF Tekken file matches the original hash. Direct ID input avoids differences in how engines split text. For each of 512 evenly spaced positions p per window, logits after IDs [0, p) predict ID p. The first position is 256. Windows have independent state.

Normalize all logits in float64. Full KL is the mean of sum(P log(P/Q)) in nats, with teacher P and student Q. The Qwen-style lower bound retains the teacher's 200 largest entries and one complement bucket, with ties resolved by ascending token ID. Compute top-1 agreement over the entire vocabulary, count flips at a teacher gap of at least two nats, and report perplexity using the actual held-out token even in the tail. The 95% intervals resample complete windows 10,000 times with seed zero. The same indices support paired differences. Tokenizers and teachers differ across models.

To check whether backend ranking depends on teacher execution, retain the two raw control directories and the student captures. Run `.cache/kld-env/bin/python scripts/nemochonk/kld/sensitivity.py NEW_REPORT.json LOOM_Q8_RUN FAF_RUN LOOM_Q4_RUN`. Append CRUCIBLE_RUN GUFO_RUN LIBOSMOS_RUN for the six-profile analysis. Pass the directories containing run.json. Differences are left minus right in nats. A negative value favors the left profile.

The pinned UD-Q4_K_XL target shards contain 394 Q8_0 tensors, 56 MXFP4 tensors and 598 FP32 tensors. The package name identifies the distribution. This benchmark does not measure a change to dense Q4 weights. Check the inventory with `PYTHONPATH=.cache/nano-llama/gguf-py .cache/kld-env/bin/python scripts/nemochonk/kld/inventory.py`.

## Ciru targets

Install the two [pinned packages](../README.md#ciru-masterclass-and-crown-speed-profiles) and prepare the native teacher and Gufo 0.42.0 Loom embed probe above. The speed phase uses the bundled Ciru serving binary. The KLD phase uses the same Gufo embed ABI as the original Loom Nano captures. This measures the target in the offline execution path. It does not evaluate draft quality or chat sampling.

```bash
scripts/loom/benchmark.sh kld --nemo ciru-masterclass
scripts/loom/benchmark.sh kld --nemo ciru-crown
```

The driver checks the model card and lock digests, then verifies each listed asset. It creates a private single-row copy of the chat preset with draft depth zero, no prefix or session cache, 32,768 context tokens and a 2,048-token prefill capacity. The Ciru programs include a native full-head FP32 export via llm.logits. The probe checks the sampler's argmax against all 262,144 logits at each selected position. Each 20-window capture requires 10 GiB of raw space. Set NANO_KLD_SCRATCH to a local scratch directory to store raw rows under PROFILE/RUN/rows there. Leave this variable set for the sensitivity check.

For paired 95% intervals, run the following with the three completed run directories and a new output file. This checks student digests and repeats full KL with both alternate teachers.

```bash
.cache/kld-env/bin/python scripts/nemochonk/kld/sensitivity.py OUTPUT.json LOOM_Q4_RUN MASTERCLASS_RUN CROWN_RUN
```
