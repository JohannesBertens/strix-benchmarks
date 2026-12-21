#!/bin/bash
set -euo pipefail
d=$PWD/.cache/nano-kld
k=scripts/nemochonk/kld
mkdir -p "$d"
lib=$PWD/.cache/nano-llama/build-hip/bin
g++ -std=c++17 -O3 -I.cache/nano-llama/{include,ggml/include} "$k/capture.cpp" -L"$lib" -Wl,-rpath,"$lib" -lllama -o "$d/teacher"
/usr/lib64/rocm/llvm/bin/clang++ -O3 -march=znver5 -flto -DNDEBUG -std=c++20 -D__HIP_PLATFORM_AMD__ -DFAF -I.cache/nemo-faf -fuse-ld=lld "$k/capture.cpp" -L.cache/nemo-faf/build/prod -lfaf_model -lfaf_kernels -lfaf_runtime -lfaf_formats -lamdhip64 -o "$d/faf"
bash scripts/loom/build.sh .cache/gufo-0.42.0 "$d/loom" "$k/loom.c"
