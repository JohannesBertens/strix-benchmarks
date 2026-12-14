#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export VERSION=0.44.19
export CRUCIBLE_BIN="$here/../../../../.cache/crucible-v0.44.19"
exec "$here/../../benchmark.sh" "$@"
