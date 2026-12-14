#!/bin/bash
# Gufo v0.41.0 checkout and output path. Link against the same image used by run.sh.
set -euo pipefail
tmp=$(mktemp -d)
image=ghcr.io/gufo-org/toolboxes/gufo-runtime:0.41.0
trap 'rm -rf "$tmp"' EXIT
podman run --rm --network none --entrypoint /bin/sh "$image" -c 'cat /nix/store/*-gufo-0.41.0/lib/gufo/libloom_text_embed.so' > "$tmp/libloom_text_embed.so"
cc -O2 -Wall -I"$1/src/models/loom/embed" scripts/loom/archive/gufo-0.41.0/capture.c -L"$tmp" -lloom_text_embed -Wl,--allow-shlib-undefined -o "$2"
