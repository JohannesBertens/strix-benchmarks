#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
src=$PWD/.cache/superroc-0.26.0
pack=$models/kingjones777/Qwen4-35B-A3B-ROCmFP4-GGUF
export LD_LIBRARY_PATH="${ROCM_PATH:-$HOME/rocm/rocm}/lib:$src/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"
export SUPERROC_TENSOR_OVERLAY="$pack/Qwen4-35B-A3B-overlay-shared-experts-Q8_0.gguf"
spec=(--speculative off)
if [[ $mode == mtp ]];then spec=(--speculative mtp --mtp-model "$pack/mtp-Qwen4-35B-A3B-Q8_0-ROCmFP4-head.gguf" --draft-tokens 2);fi
launch "$src/bin/superroc" serve --host 127.0.0.1 --port 18088 llm --model "$pack/Qwen4-35B-A3B-Q4_0-ROCmFP4-STRIX_LEAN-imatrix-hcq8-ssmf32.gguf" --served-model-name bench --context "$ctx" --sessions "$slots" "${spec[@]}"
