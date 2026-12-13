#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export VERSION=0.3.2

exec "$here/../../benchmark.sh" "$@"
