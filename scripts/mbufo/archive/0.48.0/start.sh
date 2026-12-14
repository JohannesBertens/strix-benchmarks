#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../../../common/env.sh"
draft
kv=${KV:-q8}
case "$kv" in q8|k8v4) ;; *) exit 2;; esac
if [[ $phase == waves && $mode == ar ]];then slots=${SLOTS:-8};fi
base=/models/unsloth/Qwen4-35B-A3B-GGUF
model=$base/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
if [[ $mode == mtp ]];then spec+=(--mtp-model "$base/MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf");fi
gpu+=(--ipc=host -v "$models:/models:ro" -v "${MBUFO_BIN:-$PWD/.cache/MBufo/build/strix/mbufo}:/mbufo:ro")
image=localhost/mbufo-build:1213
if [[ $phase == kld && -n ${OUT:-} ]];then
  v4=0
  if [[ $kv == k8v4 ]];then v4=1;fi
  launch "${gpu[@]}" -e MBUFO_KV_Q4=0 -e MBUFO_KV_V4="$v4" -v "$OUT:/work" "$image" /mbufo bench --model "$model" --kv-quant q8 --tokens-manifest /work/manifest.txt --dump-logits /work/rows
fi
launch "${gpu[@]}" -p 127.0.0.1:18088:8080 "$image" /mbufo serve llm --host 0.0.0.0 --port 8080 --sessions "$slots" --model "$model" --served-model-name bench --context "$ctx" --kv-quant "$kv" --think off --cache-ram-bytes 0 --max-request-bytes 67108864 --log-level info --log-progress "${spec[@]}"
