#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export VERSION=1.6.0
export FAF_CONFIG="$here/../1.6.0.conf"
exec "$here/../../benchmark.sh" "$@"
