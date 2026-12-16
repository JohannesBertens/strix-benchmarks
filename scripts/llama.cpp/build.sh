#!/usr/bin/env bash
# Build the pinned upstream server and the shared library used by the v2 reader.
set -euo pipefail
cd "$(dirname "$0")/../.."
src=.cache/llama-v1.2.0
if [[ ! -d $src ]]; then
  git clone --depth 1 --branch v1.2.0 https://github.com/ggml-org/llama.cpp "$src"
fi
test "$(git -C "$src" rev-parse HEAD)" = 7b923e60af99239b876f33c192b736623ab573cf
cmake -S "$src" -B "$src/build-hip" -DCMAKE_BUILD_TYPE=Release -DGGML_HIP=ON \
  -DAMDGPU_TARGETS=gfx1151 -DCMAKE_HIP_ARCHITECTURES=gfx1151 -DGGML_HIP_GRAPHS=ON \
  -DGGML_HIP_NO_VMM=ON -DGGML_HIP_MMQ_MFMA=ON -DLLAMA_CURL=OFF
cmake --build "$src/build-hip" --target llama-server -j "${JOBS:-6}"
