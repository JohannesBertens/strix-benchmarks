#!/usr/bin/env bash
# Build the pinned GPU-only Muse server and matching full-logit probe on Fedora.
set -euo pipefail
cd "$(dirname "$0")/../.."
suffix=
export ROCM_PATH=/usr
if [[ ${MUSE_SDK:-1} == 1 ]]; then
    suffix=-sdk
    ROCM_PATH=$HOME/rocm/rocm
fi
d=.cache/libosmos-0391$suffix
if [[ ! -d $d ]]; then
    git clone --depth 1 --branch v0.39.1 https://github.com/mrsirg97-rgb/libosmos "$d"
fi
test "$(git -C "$d" rev-parse HEAD)" = 01a3adb5d573eb1b06999a91146303ac78a4b973
git -C "$d" submodule update --init --recursive
ROCM="$ROCM_PATH" make -C "$d" -j8 serve api HIP_ARCH=gfx1151 NPU_LIBS="-no-pie -lamdhip64"
mkdir -p .cache/muse15
"$ROCM_PATH/bin/hipcc" -O2 -no-pie -I"$d/include" --offload-arch=gfx1151 scripts/muse/osmos.hip \
    -L"$d/lib" -losmos_hip -losmos -lhsa-runtime64 -lamdhip64 -o .cache/muse15/libosmos-0391$suffix
