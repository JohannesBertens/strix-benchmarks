#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
[[ $phase == speed || $phase == waves || $phase == reuse ]]
if [[ $phase == waves ]]; then slots=4; export HTR_CONTEXT=36864; fi
cache=0
if [[ $phase == reuse ]]; then slots=1; cache=1024; fi
bin=$PWD/.cache/htr/HTR-Loom-Serve-DeepSeek-v${HTR_VERSION:-0.0.6}-linux-x86_64-gfx1151/build
root=$models/deepseek-1214/htr-155
if [[ ${PLAN:-0} != 1 ]]; then
    test -s "$bin/engram_meta.bin"
    test -s "$root/engram_ssd/engram_L01.lm4"
    test -s "$root/engram_ssd/engram_L14.lm4"
fi
export DSV41_CED_TAIL=0
launch stdbuf -oL "$bin/dsv41-loom-serve" --model "$root" --kernels "$bin" --engram-meta "$bin/engram_meta.bin" \
    --host 127.0.0.1 --port 18088 --max-seqs "$slots" --max-seq-len "${HTR_CONTEXT:-196608}" \
    --max-prefill-t 2048 --dspark-k 5 --engram-cache-mib 1024 --prefix-cache-mib "$cache" --no-kv-cache
