#!/bin/bash
set -eu
# Pass an absolute path for each bind mount. Read corpus indices and IDs from stdin.
bin=$1
pkg=$2
params=$3
out=$4
preset=$5
width=$6
mkdir -p "$out"
podman run --rm -i --network none --security-opt label=disable --device /dev/kfd --device /dev/dri --group-add keep-groups --userns keep-id --ulimit memlock=-1:-1 -v "$bin:/capture:ro" -v "$pkg:/model:ro" -v "$params:/model/parameter:ro" -v "$out:/out" --entrypoint /bin/sh ghcr.io/gufo-org/toolboxes/gufo-runtime:0.42.0 -c 'exec /nix/store/*-glibc-2.44-*/lib/ld-linux-x86-64.so.2 --library-path /nix/store/*-gufo-0.42.0/lib/gufo /capture /model "$@"' sh "$preset" "$width"
