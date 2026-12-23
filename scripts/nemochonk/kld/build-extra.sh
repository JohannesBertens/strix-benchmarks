#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
export ROCM_PATH=${ROCM_PATH:-$HOME/rocm/rocm}
k=scripts/nemochonk/kld
bin=.cache/nano-kld
mkdir -p "$bin"
os=.cache/libosmos-0355
cc=("$ROCM_PATH/bin/hipcc" -std=c++20 -O3 -no-pie --offload-arch=gfx1151)
"${cc[@]}" -I"$os/include" "$k/libosmos.hip" -L"$os/lib" -losmos_hip -losmos -lhsa-runtime64 -o "$bin/libosmos"
src=.cache/crucible-v0.51.2/src
"${cc[@]}" -I"$src/engine" -I"$src" "$k/crucible.hip" -o "$bin/crucible"
