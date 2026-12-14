#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p .cache
if [[ ! -d .cache/gufo-0.42.0 ]];then
 git clone --depth 1 --branch v0.42.0 --sparse https://github.com/gufo-org/gufo .cache/gufo-0.42.0
 git -C .cache/gufo-0.42.0 sparse-checkout set src/models/loom/embed
fi
test "$(git -C .cache/gufo-0.42.0 rev-parse HEAD)" = 4c07096a292d2ae55860fab8996bac94c3f8f513
bash scripts/loom/build.sh .cache/gufo-0.42.0 .cache/capture
