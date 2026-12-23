#!/bin/bash
set -euo pipefail
dir=$PWD/.cache/muse15
mkdir -p "$dir"
for pair in llama.cpp:llama-v1.2.0 gfx1151:gfx1151-59b71652 strix-llama:strix-llama-0d74e79f; do
    src=$PWD/.cache/${pair#*:}
    lib=$src/build-hip/bin
    c++ -DEXPECTED_VOCAB=202048 -std=c++17 -O2 -I"$src/include" -I"$src/ggml/include" \
      scripts/llama.cpp/v2.cpp -L"$lib" -Wl,-rpath,"$lib" -lllama -o "$dir/${pair%:*}"
done
bash scripts/loom/build.sh .cache/gufo-0.42.0 "$dir/loom" scripts/muse/loom.c
export ROCM_PATH=${ROCM_PATH:-$HOME/rocm/rocm}
"$ROCM_PATH/bin/hipcc" -O2 -no-pie -I.cache/libosmos-0343/include --offload-arch=gfx1151 scripts/muse/osmos.hip \
    -L.cache/libosmos-0343/lib -losmos_hip -losmos -lhsa-runtime64 -o "$dir/libosmos"
