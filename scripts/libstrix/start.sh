#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
case "${QUANT:-fp8}" in
 fp8) model=Qwen/Qwen4-35B-A3B-FP8-mtp1207 ;;
 fp8-ple-control) model=Qwen/Qwen4-35B-A3B-FP8-mtp1207-ple-control ;;
 int4) model=asf0/Qwen4-35B-A3B-GPTQ-Int4; gpu+=(-e STRIX_LM_HEAD_W8=w4rescore) ;;
 *) exit 2 ;;
esac
version=${VERSION:-0.3.4}
kv=${KV:-auto}
if [[ $version != 0.3.4 ]]; then kv=${KV:-fp8}; fi
if [[ $phase == kld && -n ${STRIX_V2_WORK:-} ]]; then
  gpu+=(-v "$STRIX_V2_WORK:/work" -v "$STRIX_V2_WORK/prompt_logprob.py:/opt/venv/lib/python3.14/site-packages/vllm/v1/worker/gpu/sample/prompt_logprob.py:ro")
fi
case "$kv" in
  fp8|auto) ;;
  *) echo "KV must be fp8 or auto" >&2; exit 2 ;;
esac
# The 128k code fixture has 175,533 Qwen IDs before generation.
if [[ $phase == waves || $phase == kld ]]; then ctx=8192; fi
capacity=(--max-num-batched-tokens=16384 --max-num-seqs=16)
if [[ $phase == needle ]]; then
  # Only one request. Leave room for long-context attention scratch on shared RAM.
  gib=22
  if [[ $kv == fp8 ]]; then
    gib=12
    # Read FP8 pages directly. Widening the growing cache on each prefill
    # chunk exhausted host memory on the million-token fixture.
    gpu+=(-e STRIX_QSA_MIN_ROWS=4097)
  fi
  capacity=(--max-num-batched-tokens=4096 --max-num-seqs=1 --enforce-eager
            --kv-cache-memory-bytes="$((gib * 1024**3))")
fi
mtp=0
if [[ $mode == mtp ]];then mtp=2;fi
cache="$HOME/.cache/strix-vllm-${version//./}"
if [[ ${PLAN:-0} != 1 ]];then mkdir -p "$cache";fi
if [[ $version == 0.3.3 || $version == 0.3.4 ]];then
  metrics=(--enable-per-request-metrics --enable-prompt-tokens-details)
  if [[ $mtp == 2 ]];then metrics+=(--per-request-spec-decode-metrics summary);fi
else
  metrics=()
fi
launch "${gpu[@]}" --ipc=host --security-opt seccomp=unconfined -v "$models:/models:ro" -v "$cache:/cache" -e HF_HUB_OFFLINE=1 -e SERVED_MODEL_NAME=bench -e XDG_CACHE_HOME=/cache -e STRIX_MIN_AVAIL_GB=9 -p 127.0.0.1:18088:8000 -e MTP="$mtp" \
 "ghcr.io/asf0/strix-vllm:$version" "/models/$model" --trust-remote-code --mm-encoder-attn-backend=TRITON_ATTN \
 '--engram-config={"disk_offload":false,"cpu_offload":false}' --kv-cache-dtype="$kv" --gpu-memory-utilization=0.70 --max-model-len="$ctx" "${capacity[@]}" --no-enable-prefix-caching --language-model-only "${metrics[@]}"
