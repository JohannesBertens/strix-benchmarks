#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export VERSION=0.45.6
export MBUFO_BIN="$HOME/projects/MBufo/build/strix/mbufo" KV=q8
exec "$here/../../benchmark.sh" "$@"
