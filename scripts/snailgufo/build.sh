#!/usr/bin/env bash
# Build the native AR logits probe without modifying the user's Gufo checkout.
set -euo pipefail
cd "$(dirname "$0")/../.."
src=${GUFO_SRC:-.cache/gufo-0.42.0}
rev=c4724bfc40c97997331723f97366e17adf609d8f
root=$PWD/.cache/snailgufo
mkdir -p "$root"
work=$(mktemp -d "$root/build.XXXXXX")
patches=$PWD/.cache/qwen4-35b-strix-halo-379edb60
checkout(){
 local dir=$1 repo=$2 sha=$3
 if [[ ! -d $dir ]];then git init -q "$dir";fi
 if ! git -C "$dir" cat-file -e "$sha^{commit}" 2>/dev/null;then
   git -C "$dir" fetch --depth 1 "https://github.com/$repo.git" "$sha"
 fi
}
checkout "$src" gufo-org/gufo "$rev"
checkout "$patches" snailbrainx/qwen4-35b-strix-halo 379edb601e90efe53b06502cf678119eec263982
git -C "$src" archive "$rev" | tar -xf - -C "$work"
git -C "$patches" show 379edb601e90efe53b06502cf678119eec263982:patches/gufo-strix-halo.diff | (cd "$work" && git apply --whitespace=nowarn)
# This earlier probe has a prefill row limit but no upstream --kld-base.
probe="$work/tests/families/qwen/qwen4exp/gpu_probe.cpp"
sed 's/kld_base == "v2"/prompt == "benchmark-v2"/' scripts/gufo/v2.inc > "$work/readback.inc"
sed -i '/^  auto session = executor->CreateSession(/i #include "readback.inc"' "$probe"
grep -q 'include "readback.inc"' "$probe"
cd "$work"
cargo build --locked --release -p gufo-rust
# The HIP build image lacks Rust and XRT. Import the host static library
# with the original include directories and skip the optional NPU module.
rust=src/platform/ffi/rust_bundle/CMakeLists.txt
sed -i -n '/^add_library(gufo_rust STATIC/,$p' "$rust"
sed -i '/^add_dependencies(gufo_rust/,$d; s|^  IMPORTED_LOCATION .*|  IMPORTED_LOCATION "/k/target/release/libgufo_rust.a"|; /IMPORTED_LOCATION_/d' "$rust"
echo 'target_link_libraries(gufo_rust INTERFACE dl m pthread)' >> "$rust"
sed -i '/add_dependencies(gufo_npu gufo_npu_xrt)/d' src/platform/npu/CMakeLists.txt
cp -L "${OPUS_LIB:-/usr/lib64/libopus.so.0}" libopus.so.0
echo "target_link_libraries(gufo PRIVATE /k/libopus.so.0)" >> CMakeLists.txt
podman run --rm --network none --security-opt label=disable -v "$work:/k" -w /k \
  --entrypoint bash "${GUFO_BUILD_IMAGE:-localhost/mbufo-build:1213}" -ec '
  cmake -S . -B /k/out -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXE_LINKER_FLAGS=-no-pie \
    -DBUILD_TESTING=ON -DGUFO_EXTENSIONS=qwen4_35b_a3b -DGUFO_UUID_INCLUDE_DIR=/usr/include \
    -DGUFO_UUID_LIBRARY=/usr/lib64/libuuid.so.1 -DGUFO_XRT_INCLUDE_DIR=/usr/include \
    -DGUFO_XRT_COREUTIL_LIBRARY=/usr/lib64/libc.so.6 -DCMAKE_HIP_COMPILER=/opt/rocm/llvm/bin/clang++ \
    -DCMAKE_PREFIX_PATH=/opt/rocm -DGUFO_ENABLE_WARNINGS=OFF
  ninja -C out -j4 gufo qwen4_35b_a3b_gpu_probe'
install -m 755 out/tests/families/qwen/qwen4exp/qwen4_35b_a3b_gpu_probe "$root/probe"
install -m 755 out/gufo "$root/gufo"
install -m 644 libopus.so.0 "$root/libopus.so.0"
