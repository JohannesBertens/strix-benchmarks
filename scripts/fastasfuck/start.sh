#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
mtp=off
if [[ $mode == mtp ]];then mtp=on;fi
if [[ $phase == waves ]];then slots=8;else ctx=1048576;fi
# The server writes the PCA basis via a temporary file and atomic rename
# beside weights.faf. Give it a writable directory with read-only inputs.
cache=$PWD/.cache/fastasfuck/faf-1207
if [[ ${PLAN:-0} != 1 ]]; then mkdir -p "$cache"; fi
mounts=(-v "$models/Cheblan:/models:ro" -v "$cache:/models/faf-1207:rw")
for asset in weights.faf ngram.table generation_config.json tokenizer.json; do
  mounts+=(-v "$models/Cheblan/faf-1207/$asset:/models/faf-1207/$asset:ro")
done
launch "${gpu[@]}" --security-opt seccomp=unconfined -p 127.0.0.1:18088:5300 \
  "${mounts[@]}" -v "${FAF_CONFIG:-$PWD/scripts/fastasfuck/qwen.conf}:/tmp/qwen.conf:ro" \
  "ghcr.io/cheblan/fastasfuck:${VERSION:-1.8.0}" --config /tmp/qwen.conf \
  --host 0.0.0.0 --port 5300 --capacity "$ctx" --total-capacity "$((slots*ctx))" \
  --total-slots "$slots" --prompt-cache off --uncensor off --vision off --mtp "$mtp"
