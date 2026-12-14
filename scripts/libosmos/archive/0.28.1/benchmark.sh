#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export VERSION=0.28.1
export OSMOS_SRC="$HOME/projects/libosmos-0281"
exec "$here/../../benchmark.sh" "$@"
