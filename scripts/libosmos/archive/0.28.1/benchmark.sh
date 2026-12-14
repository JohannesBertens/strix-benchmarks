#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../../.." && pwd)
export VERSION=0.28.1
export OSMOS_SRC="${OSMOS_SRC:-$root/.cache/libosmos-0281}"
exec "$here/../../benchmark.sh" "$@"
