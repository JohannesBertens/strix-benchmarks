#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
src=$PWD/.cache/superroc-0.26.2
pack=$models/kingjones777/Qwen4-35B-A3B-ROCmFP4-GGUF
export LD_LIBRARY_PATH="${ROCM_PATH:-$HOME/rocm/rocm}/lib:$src/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"
model=$pack/Qwen4-35B-A3B-Q4_0-ROCmFP4-STRIX_LEAN-imatrix-hcq8-ssmf32.gguf
serve=("$src/bin/superroc" serve --host 127.0.0.1 --port 18088 llm --model "$model")

if [[ $mode == auto ]]; then
  # Pin the file beside the model. Auto without this file can silently omit the drafters.
  if [[ ${PLAN:-0} != 1 ]]; then
    (cd "$pack" && sha256sum --check --quiet <<<"3c749b57eb77cdf0a6b6e24249e9713f8e3bfaab0addb229b70190e3fa325acd  superroc-recipe.json")
  fi
  launch "${serve[@]}" --recipe auto --served-model-name qwen4-35b-a3b \
    --accept-any-model-name --context 262144 --sessions 1 --enable-subagents \
    --think on --reasoning-effort high --preserve-thinking on \
    --temperature 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 \
    --presence-penalty 0.0 --repeat-penalty 1.0 \
    --request-timeout-ms 1800000 --cache-floor-bytes 10737418240
fi

export SUPERROC_TENSOR_OVERLAY="$pack/Qwen4-35B-A3B-overlay-shared-experts-Q8_0.gguf"
spec=(--speculative off)
if [[ $mode == mtp ]]; then
  spec=(--speculative mtp --mtp-model "$pack/mtp-Qwen4-35B-A3B-Q8_0-ROCmFP4-head.gguf" --draft-tokens 2)
fi
launch "${serve[@]}" --served-model-name bench --context "$ctx" --sessions "$slots" "${spec[@]}"
