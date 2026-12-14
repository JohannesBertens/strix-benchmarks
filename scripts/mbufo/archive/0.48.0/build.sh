#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../../.."
T="$PWD/.cache"
mkdir -p "$T/ccache"
if [[ ! -d $T/MBufo ]];then
  git clone --depth 1 --branch v0.48.0 https://github.com/dardeaw/MBufo "$T/MBufo"
fi
test "$(git -C "$T/MBufo" rev-parse HEAD)" = f7d8404e8c5fd510f8c77795e7b4a46fc26c7490
patch="$PWD/scripts/mbufo/archive/0.48.0/mbufo-kld.patch"
if ! git -C "$T/MBufo" apply --reverse --check "$patch" 2>/dev/null;then git -C "$T/MBufo" apply "$patch";fi
podman build -t localhost/mbufo-build:1213 scripts/mbufo/archive/0.48.0
podman run --rm --security-opt label=disable --userns=keep-id -v "$T/MBufo:/src" -v "$T/ccache":/ccache -e CCACHE_DIR=/ccache -w /src localhost/mbufo-build:1213 bash -c 'CXXFLAGS="-include format" LDFLAGS="-no-pie" cmake -B build/strix -G Ninja -DCMAKE_BUILD_TYPE=Release -DENGINE_ENABLE_HIP=ON -DBUILD_TESTING=OFF -DMBUFO_ENABLE_NPU=OFF -DMBUFO_BUILD_TOOLS=OFF -DCMAKE_HIP_COMPILER=/opt/rocm/llvm/bin/clang++ -DCMAKE_HIP_COMPILER_ROCM_ROOT=/opt/rocm -DCMAKE_PREFIX_PATH=/opt/rocm -DMBUFO_RELEASE_VERSION=0.48.0 -DMBUFO_REVISION=f7d8404e8c5fd510f8c77795e7b4a46fc26c7490 && nice -n 18 cmake --build build/strix --target mbufo -j 5'
