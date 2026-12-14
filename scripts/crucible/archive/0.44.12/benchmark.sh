#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export VERSION=0.44.12
export CRUCIBLE_BIN="$here/../../../../.cache/crucible-v0.44.12"
exec "$here/../../benchmark.sh" "$@"
