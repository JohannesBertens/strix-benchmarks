#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export VERSION=0.41.0

exec "$here/../../benchmark.sh" "$@"
