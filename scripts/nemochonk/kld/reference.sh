#!/bin/bash
# Run from repository root with a new directory for the baseline and controls.
set -euo pipefail
d=$PWD/.cache/nano-kld
model=${MODELS:-$HOME/models}/nemochonk/native.gguf
exec 9>results/.lock
flock -n 9
if ss -ltnH 'sport = :18088' | grep -q . || fuser /dev/kfd /dev/dri/render*; then
    echo "Device or benchmark port in use" >&2
    exit 1
fi
ulimit -c 0
"${KLD_PYTHON:-.cache/kld-env/bin/python}" scripts/nemochonk/kld/run.py --inputs > "$d/in"
mkdir -p "$1"
for control in "${@:2}"; do
    case "$control" in
      teacher|repeat) chunk=2048 copies=1 ;;
      chunk) chunk=128 copies=1 ;;
      batch) chunk=2048 copies=2 ;;
      *) exit 2 ;;
    esac
    out="$1/$control"
    mkdir "$out"
    "$d/teacher" "$model" "$out" "$chunk" "$copies" < "$d/in" > "$out/capture.log" 2>&1
    touch "$out/done"
done
