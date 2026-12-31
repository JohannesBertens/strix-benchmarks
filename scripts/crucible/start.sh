#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
bin=${CRUCIBLE_BIN:-$PWD/.cache/crucible-v0.51.2}
ckpt=${CRUCIBLE_MODEL:-$models/heni86/Qwen4-35B-A3B-exl3-4.0bpw-hq-mtp1207}
export CRUCIBLE_PLE_HOST=1
opts=()
if [[ ${VERSION:-} == 0.63.0 ]]; then
    opts+=(--session-replay 0 --prefill-checkpoint-interval 0 --log-prefix-cache)
    if [[ $mode == ar ]]; then opts+=(--lookup 0); fi
fi
if [[ $mode == dflash2 ]];then opts+=(--lookup 0 --dflash "$models/RadixArk/Qwen4-35B-A3B-Dflash2");fi
if [[ $phase != speed ]];then ctx=5000;fi
if [[ $phase == waves && ${WAVE_PROFILE:-} =~ ^(32k|control)$ ]];then ctx=36864;fi
launch "$bin/crucible" serve "$ckpt" --no-update-check --engine "$bin/lib/libcrucible_qwen4.so" --host 127.0.0.1 --port 18088 --model-id bench --ctx "$ctx" --prefill 4096 --conversation-cache-mib 0 --streams "${QUALITY_SLOTS:-$slots}" --fit off "${opts[@]}"
