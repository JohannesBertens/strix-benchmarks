#!/usr/bin/env bash
# Build the native exporter at exactly the deployed FAF release.
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$PWD/.cache/next-load
rev=e7e5cb43eb62c95a057e257b47dcedd1bd185c5f
mkdir -p "$work"
if [[ ! -e $work/faf ]]; then
    git clone --no-checkout https://github.com/Cheblan/faf.git "$work/faf"
    git -C "$work/faf" checkout --detach "$rev"
fi
cd "$work/faf"
test "$(git rev-parse HEAD)" = "$rev"
git diff --quiet HEAD
sdk=${FAF_ROCM_ROOT:-$HOME/rocm/rocm}
flags=()
if [[ ! -f $sdk/include/hip/hip_runtime.h ]]; then
    # The local ROCm 7.14 SDK has clang and runtime libraries only.
    mkdir -p "$work/rocm"
    for d in lib amdgcn bin; do
        if [[ ! -e $work/rocm/$d ]]; then ln -s "$sdk/$d" "$work/rocm/$d"; fi
    done
    sdk=$work/rocm
    if [[ ! -e $sdk/include/hip/hip_runtime.h ]]; then
        podman run --rm --pull=never --entrypoint tar ghcr.io/asf0/strix-vllm@sha256:6c9456140c29e425e4949df20e6c72ca5ac5e2243b96ac92f066136f513c99cb \
            -C /opt/venv/lib/python3.14/site-packages/_rocm_sdk_core -chf - include | tar xf - -C "$sdk"
    fi
    flags+=("-DCMAKE_CXX_FLAGS=-I$sdk/include -include __clang_hip_runtime_wrapper.h")
fi
cmake --preset prod -DFAF_ROCM_ROOT="$sdk" "${flags[@]}"
nice -n 15 cmake --build build/prod --target dump_logits -j"${JOBS:-2}"
