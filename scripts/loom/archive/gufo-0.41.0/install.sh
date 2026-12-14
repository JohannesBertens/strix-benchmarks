#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../../.."
mkdir -p .cache
if [[ ! -d .cache/gufo ]];then
 git clone --depth 1 --branch v0.41.0 --sparse https://github.com/gufo-org/gufo .cache/gufo
 git -C .cache/gufo sparse-checkout set src/models/loom/embed
fi
bash scripts/loom/archive/gufo-0.41.0/build.sh .cache/gufo .cache/capture-041
