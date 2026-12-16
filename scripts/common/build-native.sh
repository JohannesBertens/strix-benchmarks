#!/usr/bin/env bash
# Build exactly the sources against which the row-export patches were written.
set -euo pipefail
cd "$(dirname "$0")/../.."
engine=${1:-}
case $engine in
 abyss) repo=uncrayon/zs-abyss-engine; rev=d573be601630e456d399baf1f4037fec192d478b ;;
 brane) repo=melon6142-eng/brane-amd; rev=e0174b09ffa7abab39ffd83d216179b8354f148c ;;
 strix-qwen4) repo=Nowayz/strix-qwen4; rev=96959d641add3bb917a80cd82fc970519ebad282 ;;
 ugollm) repo=uvar-apps/ugollm; rev=9d1ca3834cb306b4d6b872ba30c9a8ca345d0092 ;;
 *) echo 'Usage: build-native.sh abyss|brane|strix-qwen4|ugollm' >&2;exit 2;;
esac
src="$PWD/.cache/${repo##*/}-${rev:0:8}"
if [[ ! -d $src ]];then
 git init -q "$src"
 git -C "$src" fetch --depth 1 "https://github.com/$repo.git" "$rev"
 git -C "$src" checkout --detach FETCH_HEAD
fi
test "$(git -C "$src" rev-parse HEAD)" = "$rev"
patch="$PWD/scripts/$engine/capture.patch"
cd "$src"
if [[ $engine != ugollm ]];then
 if ! git apply -R --check "$patch" 2>/dev/null;then git apply "$patch";fi
fi
case $engine in
 abyss) prim=$PWD/../rocprim-7.0.2
        # Clang 20 requires the alignment attribute before the HIP storage qualifier.
        sed -E -i "s/__shared__ +(alignas[(][^)]*[)])/\\1 __shared__/g" kernels/*.hip
        if [[ ! -d $prim ]];then
          git clone --depth 1 -b rocm-7.0.2 https://github.com/ROCm/rocPRIM.git "$prim"
        fi
        test "$(git -C "$prim" rev-parse HEAD)" = e8156373f17b6a2071d75a9ec9e8de29e98cabca
        header=$prim/rocprim/include/rocprim/rocprim_version.hpp
        sed -e "s/@rocprim_VERSION_NUMBER@/400001/g;s/@rocprim_VERSION_MAJOR@/4/g;s/@rocprim_VERSION_MINOR@/0/g;s/@rocprim_VERSION_PATCH@/1/g" "$header.in" >"$header"
        export CPLUS_INCLUDE_PATH="$prim/rocprim/include${CPLUS_INCLUDE_PATH:+:$CPLUS_INCLUDE_PATH}"
        HIPCC=${HIPCC:-/usr/bin/hipcc} cargo build --locked --release --bin abyss ;;
 brane) rocm=${ROCM_PATH:-$HOME/rocm/rocm}
        HIP_CLANG="$rocm/llvm/bin/clang++" ROCM_LIB_DIR="$rocm/lib" bash scripts/build_hip_gfx1151.sh ;;
 strix-qwen4) cmake -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_HIP_ARCHITECTURES=gfx1151 -DCMAKE_POSITION_INDEPENDENT_CODE=ON
              cmake --build build --target strix-qwen4 -j "${JOBS:-6}" ;;
 ugollm) uv sync --frozen --no-dev ;;
esac
