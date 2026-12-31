#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
d=.cache/htr
version=${HTR_VERSION:-0.0.6}
case "$version" in
  0.0.6) sha=bfd027cdeb382328cc241d84200f7bcd2fba44d9daf1bb0059b1805833c7b272 ;;
  0.0.7) sha=02208337a20912da178009d47e94db946335a1844464e91da99f9ea3bd9d41a6 ;;
  *) exit 2 ;;
esac
pkg=HTR-Loom-Serve-DeepSeek-v$version-linux-x86_64-gfx1151
mkdir -p "$d"
cd "$d"
if [[ ! -s $pkg.tar.gz ]]; then
    curl -fsSL --retry 4 "https://github.com/HawgAuto/HTR-Loom-Serve-DeepSeek/releases/download/v$version/$pkg.tar.gz" -o "$pkg.part"
    mv "$pkg.part" "$pkg.tar.gz"
fi
echo "$sha  $pkg.tar.gz" | sha256sum -c
tar --no-same-owner -xzf "$pkg.tar.gz"
test -x "$pkg/build/dsv41-loom-serve"
test -s "$pkg/build/engram_meta.bin"
(cd "$pkg" && sha256sum --quiet -c SHA256SUMS)
