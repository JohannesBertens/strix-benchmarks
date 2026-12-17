#!/usr/bin/env bash
# Build the server and its ABI-matched libllama together.
set -euo pipefail
cd "$(dirname "$0")/../.."
case "${1:-}" in
 hon6) repo=hon6/hon6-qwen4-inference; rev=7c144af9767765196b01fd1f577ab24bc084ae08 ;;
 strix-llama) repo=halo-box/strix-llama.cpp; rev=0d74e79f9a7c06806e15ae029ca9e3b841b21031 ;;
 gfx1151) repo=ggml-org/llama.cpp; rev=59b716523f1ba73be12a9f0f51eb4c072b7fa523 ;;
 *) echo 'Usage: build-fork.sh hon6|strix-llama|gfx1151' >&2;exit 2;;
esac
src="$PWD/.cache/$1-${rev:0:8}"
checkout(){
 local dest=$1 repo=$2 sha=$3
 if [[ ! -d $dest ]];then
    git init -q "$dest"
    git -C "$dest" fetch --depth 1 "https://github.com/$repo.git" "$sha"
    git -C "$dest" checkout --detach FETCH_HEAD
 fi
 test "$(git -C "$dest" rev-parse HEAD)" = "$sha"
}
checkout "$src" "$repo" "$rev"
extra=()
if [[ $1 == gfx1151 ]];then
 patches=$PWD/.cache/qwen4-gfx1151-engine-4bf73a8a
 checkout "$patches" lide4144/qwen4-gfx1151-engine 4bf73a8ab3308958857085f9e465b45e565a9236
 if [[ ! -f $src/.patches-applied ]];then
   git -C "$src" apply --whitespace=nowarn "$patches"/fork-patches/*.patch
   touch "$src/.patches-applied"
 fi
elif [[ $1 == hon6 ]]; then
 source scripts/common/rocprim.sh
 cub=$PWD/.cache/hipcub-7.0.2
 checkout "$cub" ROCm/hipCUB 1acc113aa1ab93390de8f3913c26914da5bf0f3d
 header=$cub/hipcub/include/hipcub/hipcub_version.hpp
 sed -e "s/@hipcub_VERSION_NUMBER@/400000/g;s/@hipcub_VERSION_MAJOR@/4/g;s/@hipcub_VERSION_MINOR@/0/g;s/@hipcub_VERSION_PATCH@/0/g" "$header.in" >"$header"
 export CPLUS_INCLUDE_PATH="$cub/hipcub/include:$CPLUS_INCLUDE_PATH"
 extra+=(-DCMAKE_HIP_FLAGS=-DGGML_HIP_NO_KPRO)
fi
cmake -S "$src" -B "$src/build-hip" -DCMAKE_BUILD_TYPE=Release -DGGML_HIP=ON \
 -DGGML_HIP_GRAPHS=ON -DGGML_HIP_NO_VMM=ON -DAMDGPU_TARGETS=gfx1151 \
 -DCMAKE_HIP_ARCHITECTURES=gfx1151 -DLLAMA_CURL=OFF "${extra[@]}"
cmake --build "$src/build-hip" --target llama-server -j "${JOBS:-6}"
