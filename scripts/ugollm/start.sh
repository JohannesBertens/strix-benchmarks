#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
weights
src=$PWD/.cache/ugollm-9d1ca383
export DEV=AMD JITBEAM=2
if [[ -n ${BENCH_ROWS:-} ]];then
 launch "$src/.venv/bin/python" scripts/ugollm/capture.py "$models/$file" "$BENCH_ROWS"
fi
depth=0
if [[ $mode == mtp ]];then depth=2;fi
launch "$src/.venv/bin/ugollm" serve "$models/$file" --host 127.0.0.1 --port 18088 --ctx "$ctx" --sessions "$slots" --speculative "$depth" --copy 0 --state-checkpoints 0
