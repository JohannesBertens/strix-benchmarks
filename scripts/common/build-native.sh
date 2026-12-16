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
if [[ $engine == abyss ]];then source scripts/common/rocprim.sh;fi
cd "$src"
if [[ $engine != ugollm ]];then
 if ! git apply -R --check "$patch" 2>/dev/null;then git apply "$patch";fi
fi
case $engine in
 abyss)
        # Clang 20 requires the alignment attribute before the HIP storage qualifier.
        sed -E -i "s/__shared__ +(alignas[(][^)]*[)])/\\1 __shared__/g" kernels/*.hip
        HIPCC=${HIPCC:-/usr/bin/hipcc} cargo build --locked --release --bin abyss ;;
 brane) rocm=${ROCM_PATH:-$HOME/rocm/rocm}
        HIP_CLANG="$rocm/llvm/bin/clang++" ROCM_LIB_DIR="$rocm/lib" bash scripts/build_hip_gfx1151.sh ;;
 strix-qwen4) cmake -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_HIP_ARCHITECTURES=gfx1151 -DCMAKE_POSITION_INDEPENDENT_CODE=ON
              cmake --build build --target strix-qwen4 -j "${JOBS:-6}" ;;
 ugollm) uv sync --frozen --no-dev ;;
esac
