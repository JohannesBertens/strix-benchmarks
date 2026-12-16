#!/usr/bin/env bash
# Build the native AR logits probe without modifying the user's Gufo checkout.
set -euo pipefail
cd "$(dirname "$0")/../.."
src=${GUFO_SRC:-.cache/gufo-0.42.0}
rev=4c07096a292d2ae55860fab8996bac94c3f8f513
root=$PWD/.cache/gufo-v2
mkdir -p "$root"
work=$(mktemp -d "$root/build.XXXXXX")
git -C "$src" archive "$rev" | tar -xf - -C "$work"
sed -i '/^  if (!kld_base.empty()) {/r scripts/gufo/v2.inc' "$work/tests/families/qwen/qwen4exp/gpu_probe.cpp"
cd "$work"
cargo build --locked --release -p gufo-rust
# The HIP build image lacks Rust and XRT. Import the host static library
# with the original include directories and skip the optional NPU module.
rust=src/platform/ffi/rust_bundle/CMakeLists.txt
sed -i -n '/^add_library(gufo_rust STATIC/,$p' "$rust"
sed -i '/^add_dependencies(gufo_rust/,$d; s|^  IMPORTED_LOCATION .*|  IMPORTED_LOCATION "/k/target/release/libgufo_rust.a"|; /IMPORTED_LOCATION_/d' "$rust"
echo 'target_link_libraries(gufo_rust INTERFACE dl m pthread)' >> "$rust"
sed -i '/add_dependencies(gufo_npu gufo_npu_xrt)/d' src/platform/npu/CMakeLists.txt
podman run --rm --network none --security-opt label=disable -v "$work:/k" -w /k \
  --entrypoint bash "${GUFO_BUILD_IMAGE:-localhost/mbufo-build:1213}" -ec '
  cmake -S . -B /k/out -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXE_LINKER_FLAGS=-no-pie \
    -DBUILD_TESTING=ON -DGUFO_EXTENSIONS=qwen4_35b_a3b -DGUFO_UUID_INCLUDE_DIR=/usr/include \
    -DGUFO_UUID_LIBRARY=/usr/lib64/libuuid.so.1 -DGUFO_XRT_INCLUDE_DIR=/usr/include \
    -DGUFO_XRT_COREUTIL_LIBRARY=/usr/lib64/libc.so.6 -DCMAKE_HIP_COMPILER=/opt/rocm/llvm/bin/clang++ \
    -DCMAKE_PREFIX_PATH=/opt/rocm -DGUFO_ENABLE_WARNINGS=OFF
  ninja -C out -j4 qwen4_35b_a3b_gpu_probe'
install -m 755 out/tests/families/qwen/qwen4exp/qwen4_35b_a3b_gpu_probe "$root/probe"
