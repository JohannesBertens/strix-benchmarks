#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
bin=${CRUCIBLE_BIN:-$PWD/.cache/crucible-v0.44.33}
ckpt=${CRUCIBLE_MODEL:-$models/heni86/Qwen4-35B-A3B-exl3-4.0bpw-hq-mtp1207}
export CRUCIBLE_PLE_HOST=1
opts=()
if [[ $mode == dflash2 ]];then opts+=(--dflash "$models/RadixArk/Qwen4-35B-A3B-Dflash2");fi
if [[ $phase != speed ]];then ctx=5000;fi
launch "$bin/crucible" serve "$ckpt" --no-update-check --engine "$bin/lib/libcrucible_qwen4.so" --host 127.0.0.1 --port 18088 --model-id bench --ctx "$ctx" --prefill 4096 --lookup 0 --conversation-cache-mib 0 --streams "$slots" --fit off "${opts[@]}"
