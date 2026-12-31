#!/usr/bin/env bash
set -euo pipefail
src=.cache/crucible-v0.63.0/src
test "$(git -C "$src" rev-parse HEAD)" = 986eb9d1169e7678dc3c3526ae8622f01deb7b13
export ROCM_PATH=${ROCM_PATH:-$HOME/rocm/rocm}
export PATH="$ROCM_PATH/bin:$PATH"
mkdir -p .cache/nano-kld
work=$(mktemp -d .cache/nano-kld/build.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
flags=(-std=c++20 -O3 --offload-arch=gfx1151 -I"$src/engine" -I"$src")
# The two translation units include the same externally linked kernels
# from exl3/front_order.h. Give the draft unit private names for its copies.
hipcc "${flags[@]}" -c -DFrontColumnsKernel=DraftFrontColumnsKernel \
  -DEngineToFrontKernel=DraftEngineToFrontKernel \
  "$src/engine/model/nemochonk/dflash2_kernels.hip" -o "$work/draft.o" &
draft=$!
hipcc "${flags[@]}" -c scripts/nemochonk/kld/crucible.hip -o "$work/probe.o"
wait "$draft"
hipcc --offload-arch=gfx1151 -no-pie "$work/probe.o" "$work/draft.o" -o "$work/probe"
install -m 755 "$work/probe" .cache/nano-kld/crucible-0630
