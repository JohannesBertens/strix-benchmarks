#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
src=.cache/paoai-2.3.0
if [[ ! -d $src ]]; then
  git clone --depth 1 --branch v2.3.0-35b https://github.com/guevae2/paoai-engine "$src"
fi
test "$(git -C "$src" rev-parse HEAD)" = ee35d1a82a831c6afcb2f36b82e37b4b7ef0f0af
image=$(cat scripts/paoai/image.txt)
cid=$(podman create --network none "$image")
trap 'podman rm "$cid" >/dev/null' EXIT
podman cp "$cid:/opt/paoai/lib/35b/libllama.so.0" "$src/libllama.so.0"
c++ -O2 -std=c++17 -I"$src/include" -I"$src/ggml/include" scripts/paoai/v2.cpp \
  "$src/libllama.so.0" -Wl,--allow-shlib-undefined -o "$src/capture"
podman run --rm --network none --security-opt label=disable --entrypoint bash \
  -v "$PWD/$src/capture:/capture:ro" "$image" -c \
  'source /opt/paoai/profiles.sh; env "${ENGINE_35B_GPU_ENV[@]}" /capture; test "$?" = 2'
