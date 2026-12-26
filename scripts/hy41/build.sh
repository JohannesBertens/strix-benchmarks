#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
d=.cache/warpgrid/src
if [[ ! -d $d ]]; then
    git clone --depth 1 --branch v0.12.0 --single-branch https://github.com/cglab-public/warpgrid.git "$d"
fi
test "$(git -C "$d" rev-parse HEAD)" = 1b43920ff3859fbae6c32d49370a30f593f87ca1
git -C "$d" diff --exit-code HEAD
make -C "$d" ROCM=1 ROCM_ARCH=gfx1151 -j"${JOBS:-3}" warpgrid
