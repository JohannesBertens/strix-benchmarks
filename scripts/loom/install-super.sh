#!/usr/bin/env bash
# Keep the publisher's weights and programs intact. Overlay in a local package.
set -euo pipefail
cd "$(dirname "$0")/../.."
src=$PWD/.cache/qwen4-ciru-super-e294582c
rev=e294582cb428134714b497ebfea0fbcd566d237a
if [[ ! -d $src ]];then
 git init -q "$src"
 git -C "$src" fetch --depth 1 https://github.com/DuragonYama/qwen4-ciru-super "$rev"
 git -C "$src" checkout --detach FETCH_HEAD
fi
test "$(git -C "$src" rev-parse HEAD)" = "$rev"
base=${CIRU_BASE:-${MODELS:-$HOME/models}/ciruai/Qwen4-35B-A3B-Ciru-MASTERCLASS-v61}
dst=$PWD/.cache/ciru-super-e294582c
test -d "$base/parameter"
if [[ ! -d $dst ]]; then
 mkdir "$dst"
 cp -r "$base/program" "$dst/"
 cp "$base"/*.json "$dst/"
 if [[ -f $base/tokenizer.json ]];then cp "$base/tokenizer.json" "$dst/";fi
 ln -s "$(realpath "$base/parameter")" "$dst/parameter"
fi
(cd "$src"; find . -name '*.loom' -type f -print0 | xargs -0 cp --parents -t "$dst/program")
cp "$src/presets/model-c16.json" "$dst/model.json"
