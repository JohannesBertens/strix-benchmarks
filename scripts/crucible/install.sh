#!/usr/bin/env bash
# The unified release includes the HTTP server and plugins. The gen CLI
# comes from the same commit, using the upstream Qwen4 build target.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
bin=${CRUCIBLE_BIN:-$here/../../.cache/crucible-v0.44.33}
mkdir -p "$bin/lib"
cd "$bin"
read -r digest archive < "$here/crucible-sha256.txt"
if ! echo "$digest  $archive" | sha256sum --status -c -;then
  curl -fL --retry 3 "https://github.com/jaedync/crucible-strix-halo/releases/download/v0.44.33/$archive" -o "$archive"
fi
sha256sum -c "$here/crucible-sha256.txt"
tar xzf "$archive" crucible libcrucible_qwen4.so manifest.json
ln -sfn ../libcrucible_qwen4.so lib/libcrucible_qwen4.so
if [[ ! -d src ]];then
  git clone --depth 1 --branch v0.44.33 https://github.com/jaedync/crucible-strix-halo src
fi
test "$(git -C src rev-parse HEAD)" = 9d8195ef8d40fcf166289e51acd7c0415fcf54f8
export ROCM_PATH=${ROCM_PATH:-$HOME/rocm/rocm}
export PATH="$ROCM_PATH/bin:$PATH"
make -C src -j"${JOBS:-3}" qwen4-engine ROCM_PATH="$ROCM_PATH"
install -m 755 src/build/engine/crucible-qwen4 crucible-qwen4
