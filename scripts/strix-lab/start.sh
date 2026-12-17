#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
src=$PWD/.cache/strix-lab
asset=$src/qwen4-35b-a3b-q4_k.gguf
spec=()
if [[ $mode == ar ]]; then spec=(--no-mtp --moe-topk 8 --moe-norm-scale none --http-batch 0);fi
calibration=$src/calibration.ids
if [[ ${PLAN:-0} != 1 ]]; then
 calibration=$OUT/calibration.ids
 tr ',' ' ' <data/speed/prose_4k.ids >"$calibration"
fi
launch "$src/build/strix-serve" --model qwen4-35b-a3b --asset "$asset" --bind 127.0.0.1 --port 18088 -- --prompt-ids "$calibration" --generate 128 --context "$ctx" "${spec[@]}"
