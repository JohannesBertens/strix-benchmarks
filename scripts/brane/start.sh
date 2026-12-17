#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
export BENCH_RAW=1
if [[ $phase == speed ]];then export BENCH_IGNORE_EOS=1;fi
# The asynchronous prewarmer retains raw PLE mappings beyond shutdown.
export BRANE_NO_PLE_PREWARM=1
pack="$models/dubugomi/brane-amd-qwen4-35b-a3b-gfx1151"
ple="$models/Qwen/Qwen4-35B-A3B-FP8-96ea0a85-original"
spec=(--no-spec)
if [[ $mode == mtp ]];then spec=(--mtp "$pack/qwen4-mtp-1207-g4.q4h");fi
if [[ -n ${BENCH_ROWS:-} ]]; then ctx=4096;fi
export LD_LIBRARY_PATH="${ROCM_PATH:-$HOME/rocm/rocm}/lib:${LD_LIBRARY_PATH:-}"
launch .cache/brane-amd-e0174b09/target/release/qwen4_hip --q4h "$pack/qwen4-g34mix.q4h" --tokenizer "$pack/tiktoken.model" --ple-dir "$ple" --slots "$slots" --max-seq "$ctx" --serve 18088 "${spec[@]}"
