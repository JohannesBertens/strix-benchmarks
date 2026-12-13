#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export VERSION=0.44.0
export CRUCIBLE_BIN="${MODELS:-$HOME/models}/heni86/crucible-v0.44.0"
exec "$here/../../benchmark.sh" "$@"
