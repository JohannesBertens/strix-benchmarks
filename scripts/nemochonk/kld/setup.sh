#!/bin/bash
# Fedora Strix Halo host with ROCm in /usr. Run from repository root.
set -euo pipefail
checkout() {
    local src=.cache/$1
    if [[ ! -d $src ]]; then
        git init -q "$src"
        git -C "$src" fetch --depth 1 "https://github.com/$2" "$3"
        git -C "$src" checkout --detach FETCH_HEAD
    fi
    [[ $(git -C "$src" rev-parse HEAD) == "$3" ]] && git -C "$src" diff --quiet HEAD || {
        echo "Expected clean $src at $3" >&2
        exit 1
    }
}
checkout nano-llama ggml-org/llama.cpp 71cc0a444e7dd81c600c660a3a863158bc7e2ddf
checkout nemo-faf Cheblan/faf b17638883f3afed2117233b183b8c4031ef062bd
checkout gufo-0.42.0 gufo-org/gufo 4c07096a292d2ae55860fab8996bac94c3f8f513
src=.cache/nano-llama
cmake -S "$src" -B "$src/build-hip" -DCMAKE_BUILD_TYPE=Release -DGGML_HIP=ON \
    -DAMDGPU_TARGETS=gfx1151 -DCMAKE_HIP_ARCHITECTURES=gfx1151 -DGGML_HIP_NO_VMM=ON \
    -DGGML_HIP_MMQ_MFMA=ON -DLLAMA_CURL=OFF
cmake --build "$src/build-hip" --target llama -j 8
src=.cache/nemo-faf
cmake -S "$src" -B "$src/build/prod" -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DFAF_ROCM_ROOT=/usr -DCMAKE_C_COMPILER=/usr/lib64/rocm/llvm/bin/clang \
    -DCMAKE_CXX_COMPILER=/usr/lib64/rocm/llvm/bin/clang++
cmake --build "$src/build/prod" --target faf_model -j 5
bash scripts/nemochonk/kld/build.sh
