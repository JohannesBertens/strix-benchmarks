#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
export BENCH_RAW=1
weights
depth=0
if [[ $mode == mtp ]];then depth=auto;fi
if [[ -n ${BENCH_ROWS:-} ]]; then ctx=4096;fi
launch .cache/strix-qwen4-96959d64/build/strix-qwen4 -m "$models/$file" --mtp "$depth" --ctx "$ctx" --model-id bench --host 127.0.0.1 --serve 18088 --cache-ram-gb 0
