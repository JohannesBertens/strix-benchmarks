#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
source_model=${LOOM_MODEL:-$models/ciruai/Qwen4-35B-A3B-Ciru-CROWN}
if [[ $source_model == */Qwen4-35B-A3B-Ciru-CROWN && $mode == ar ]];then export SMALL_PREFILL=${SMALL_PREFILL:-1};fi
preset=${PRESET:-vision-${mode%2}}
if [[ $mode == dflash2 ]];then preset=${PRESET:-vision-dflash-1m-c8};fi
if [[ $mode == auto ]];then preset=${PRESET:-vision-mtp};fi
out=${OUT:-$PWD/results/loom/manual-$$}
if [[ ${PLAN:-0} != 1 ]];then
  mkdir -p "$out/package"
  python3 scripts/loom/prepare.py "$source_model" "$out/package" "$preset" "$mode" "$phase"
fi
memory=(--pool_backing=elastic --memory_bytes=110000000000)
if [[ ${FIXED:-0} == 1 || ${COMPACT:-0} == 1 ]];then memory=(--pool_backing=fixed);fi
launch loom-serve --model="$out/package" --preset="$preset" '--device=amdgpu://?completion_spin_ns=4294967295' "${memory[@]}" --listen=127.0.0.1:18088 --heartbeat_ms=1000
