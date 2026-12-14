#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../../.." && pwd)
export VERSION=0.45.6
export MBUFO_BIN="${MBUFO_BIN:-$root/.cache/MBufo-0456/build/strix/mbufo}" KV=q8
exec "$here/../0.48.0/benchmark.sh" "$@"
