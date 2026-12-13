#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export VERSION=0.42.13
export CRUCIBLE_BIN="${MODELS:-$HOME/models}/heni86/crucible-v0.42.13"
exec "$here/../../benchmark.sh" "$@"
