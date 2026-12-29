#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
[[ ( $phase == speed || $phase == waves ) && $mode == mtp ]]
case ${FLASH_PROFILE:?} in
  masterclass) budget=121000000000 ;;
  crown) budget=122800000000 ;;
  *) exit 2 ;;
esac
pkg=${OUT:-$PWD/.cache/flash/plan}/package
if [[ ${PLAN:-0} != 1 ]]; then
    python3 scripts/flash/prepare.py "$models/mistral-5-flash/$FLASH_PROFILE" "$pkg"
fi
unset LOOM_SERVE_PREFIX_CACHE_DIR
export LOOM_SERVE_PREFIX_TAIL=0
slabs=()
if [[ $FLASH_PROFILE == crown ]]; then slabs=(--weight_slab_bytes=64mib --state_slab_bytes=8mib); fi
launch "$PWD/.cache/loom-ciru6/bin/loom-serve" --model="$pkg/model.json" --preset=chat \
    '--device=amdgpu://?completion_spin_ns=4294967295' --pool_backing=elastic \
    "${slabs[@]}" --memory_bytes="$budget" --listen=127.0.0.1:18088 --heartbeat_ms=1000 --request_body_bytes=67108864
