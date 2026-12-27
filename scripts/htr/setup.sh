#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
d=.cache/htr
pkg=HTR-Loom-Serve-DeepSeek-v0.0.6-linux-x86_64-gfx1151
mkdir -p "$d"
cd "$d"
if [[ ! -s $pkg.tar.gz ]]; then
    curl -fsSL --retry 4 "https://github.com/HawgAuto/HTR-Loom-Serve-DeepSeek/releases/download/v0.0.6/$pkg.tar.gz" -o "$pkg.part"
    mv "$pkg.part" "$pkg.tar.gz"
fi
echo "bfd027cdeb382328cc241d84200f7bcd2fba44d9daf1bb0059b1805833c7b272  $pkg.tar.gz" | sha256sum -c
tar --no-same-owner -xzf "$pkg.tar.gz"
test -x "$pkg/build/dsv41-loom-serve"
test -s "$pkg/build/engram_meta.bin"
(cd "$pkg" && sha256sum --quiet -c SHA256SUMS)
