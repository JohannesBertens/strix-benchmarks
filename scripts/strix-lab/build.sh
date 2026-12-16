#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
src=$PWD/.cache/strix-lab
rev=9aab39acfe72ba18ce153cebc9dc63f4340d03f0
if [[ ! -d $src ]]; then
 git init -q "$src"
 git -C "$src" fetch --depth 1 https://github.com/hyukudan/strix-halo-engine-lab "$rev"
 git -C "$src" checkout --detach FETCH_HEAD
fi
test "$(git -C "$src" rev-parse HEAD)" = "$rev"
if [[ ${1:-} == convert ]];then
 hf=${MODELS:-$HOME/models}/Qwen/Qwen4-35B-A3B-c93e56b8
 mkdir -p "$src/hf"
 for f in "$hf"/*.safetensors "$hf"/config.json "$hf"/model.safetensors.index.json;do
   ln -sfn "$(realpath "$f")" "$src/hf/"
 done
 for f in tokenizer_config.json tiktoken.model;do
   curl -fLSs --retry 3 "https://huggingface.co/Qwen/Qwen4-35B-A3B/resolve/c93e56b88723044caa5fb44d752795e41f7a0cc8/$f" -o "$src/hf/$f"
 done
 (cd "$src/hf";sha256sum -c <<'HASH'
905ca410d792e6ac350c8b3047f49ea51ab5e9a2e83f054226a68cf458112d15  tokenizer_config.json
0962a705e31bbe4a227efd28017240ad97378a5aeb16ea0fa0b818048dda7315  tiktoken.model
HASH
 )
 exec .cache/kld-env/bin/python "$src/tools/qwen4/convert.py" "$src/hf" "$src/qwen4-35b-a3b-q4_k.gguf" --pack q4_k --jobs "${JOBS:-4}" --receipt "$src/receipt.json"
fi
rocm=${ROCM_PATH:-/usr/lib64/rocm}
export PATH="$rocm/bin:$PATH"
cmake -S "$src" -B "$src/build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
 -DCMAKE_HIP_ARCHITECTURES=gfx1151 -DCMAKE_HIP_COMPILER="$rocm/llvm/bin/clang++" \
 -DSTRIX_WARNINGS_AS_ERRORS=OFF -DSTRIX_ENABLE_HIP_RUNTIME=ON -DSTRIX_USE_OPENSSL_SHA256=ON \
 -DSTRIX_ENABLE_EXPERIMENTAL_Q4K_A8_RUNTIME=ON
ninja -C "$src/build" -j "${JOBS:-5}" strix-tokenize strix-hip-decode-token strix strix-serve
