#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export VERSION=0.27.0
export OSMOS_SRC="$HOME/projects/libosmos"
exec "$here/../../benchmark.sh" "$@"
