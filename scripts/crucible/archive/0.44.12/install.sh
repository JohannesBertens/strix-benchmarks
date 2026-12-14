#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
bin=${CRUCIBLE_BIN:-$here/../../../../.cache/crucible-v0.44.12}
mkdir -p "$bin/lib"
cd "$bin"
while read -r sha name;do
  curl -fL --retry 3 "https://github.com/jaedync/crucible-strix-halo/releases/download/v0.44.12/$name" -o "$name"
  echo "$sha  $name" | sha256sum -c -
  case "$name" in
    crucible-qwen4*) dst=crucible-qwen4 ;;
    crucible-v*) dst=crucible ;;
    lib*) dst=lib/libcrucible_qwen4.so ;;
    *) exit 2 ;;
  esac
  gzip -dc "$name" > "$dst"
  chmod +x "$dst"
done < "$here/crucible-sha256.txt"
