#!/usr/bin/env bash
# Build the pinned API, inference worker and native logit reader.
set -euo pipefail
cd "$(dirname "$0")/../.."
helper=$PWD/scripts/libosmos/resident.hip
version=${VERSION:-0.34.3}
case "$version" in
  0.34.2) commit=0d26ae1a5aec7403983f8a56d9cc62835c3009b7 ;;
  0.34.3) commit=ca882b33276eda59a88920c48b9050d5fe2d4267 ;;
  0.35.5) commit=b355dd54c791ee381acc7af85a9c0b2aecfbbab2 ;;
  *) echo "Unsupported libosmos version: $version" >&2; exit 2 ;;
esac
src=${OSMOS_SRC:-$PWD/.cache/libosmos-${version//./}}
if [[ ! -d $src ]];then
  git clone --depth 1 --branch "v$version" https://github.com/mrsirg97-rgb/libosmos "$src"
fi
cd "$src"
test "$(git rev-parse HEAD)" = "$commit"
git submodule update --init --recursive
export ROCM_PATH=${ROCM_PATH:-$HOME/rocm/rocm}
export PATH="$ROCM_PATH/bin:$PATH"
make -j"${JOBS:-6}" serve api bin/bench/q4x_kld HIPCC="$ROCM_PATH/bin/hipcc" HIP_ARCH=gfx1151 NPU_LIBS=-no-pie
if [[ ! -e bin/q4x_kld ]];then ln -s bench/q4x_kld bin/q4x_kld;fi
hipcc -O2 -no-pie -Iinclude -Itools/bench --offload-arch=gfx1151 "$helper" \
  -Llib -losmos_hip -losmos -lhsa-runtime64 -o bin/kld_resident
