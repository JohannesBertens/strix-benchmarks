#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
mtp=off
if [[ $mode == mtp ]];then mtp=on;fi
if [[ $phase == waves ]];then slots=8;else ctx=1048576;fi
launch "${gpu[@]}" --security-opt seccomp=unconfined -p 127.0.0.1:18088:5300 -v "$models/Cheblan:/models:ro" -v "${FAF_CONFIG:-$PWD/scripts/fastasfuck/qwen.conf}:/tmp/qwen.conf:ro" "ghcr.io/cheblan/fastasfuck:${VERSION:-1.8.0}" --config /tmp/qwen.conf --host 0.0.0.0 --port 5300 --capacity "$ctx" --total-capacity "$((slots*ctx))" --total-slots "$slots" --prompt-cache off --uncensor off --vision off --mtp "$mtp" --draft-head-2stage off --lm-head-2stage off --suffix-draft off
