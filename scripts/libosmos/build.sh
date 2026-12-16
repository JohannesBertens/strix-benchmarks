#!/usr/bin/env bash
# Build the pinned API, inference worker and native logit reader.
set -euo pipefail
cd "$(dirname "$0")/../.."
helper=$PWD/scripts/libosmos/resident.hip
src=${OSMOS_SRC:-$PWD/.cache/libosmos-0303}
if [[ ! -d $src ]];then
  git clone --depth 1 --branch v0.30.3 https://github.com/mrsirg97-rgb/libosmos "$src"
fi
cd "$src"
test "$(git rev-parse HEAD)" = 3db437ae8493d80db9c8359006be5860ce3e715e
git submodule update --init --recursive
export ROCM_PATH=${ROCM_PATH:-$HOME/rocm/rocm}
export PATH="$ROCM_PATH/bin:$PATH"
make -j"${JOBS:-6}" serve api bin/bench/q4x_kld HIPCC="$ROCM_PATH/bin/hipcc" HIP_ARCH=gfx1151 NPU_LIBS=-no-pie
if [[ ! -e bin/q4x_kld ]];then ln -s bench/q4x_kld bin/q4x_kld;fi
hipcc -O2 -no-pie -Iinclude -Itools/bench --offload-arch=gfx1151 "$helper" \
  -Llib -losmos_hip -losmos -lhsa-runtime64 -o bin/kld_resident
