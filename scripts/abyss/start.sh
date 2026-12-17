#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
file=.cache/zs-abyss-engine-d573be60/q4-hq.gguf
bin=.cache/zs-abyss-engine-d573be60/target/release/abyss
# A perplexity chunk omits its final boundary prediction. Fit the entire window.
export ABYSS_QWEN4_PREFILL_CHUNK=2048
if [[ $phase == speed ]];then export BENCH_RAW=1;fi
if [[ -n ${BENCH_ROWS:-} ]]; then
 launch "$bin" --engine qwen4 --model "$file" --ctx-size 4096 --no-mtp --ppl "$BENCH_ROWS/windows.txt"
fi
spec=--no-mtp
if [[ $mode == mtp ]];then spec=--mtp;fi
launch "$bin" serve 127.0.0.1:18088 --engine qwen4 --model "$file" --ctx-size "$ctx" --alias bench "$spec" --max-seqs "$((slots > 8 ? 8 : slots))"
