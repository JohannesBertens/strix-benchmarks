#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export VERSION=ciru-v6.1
export LOOM_MODEL="${MODELS:-$HOME/models}/ciruai/Qwen4-35B-A3B-Ciru-MASTERCLASS-v61"
exec "$here/../../benchmark.sh" "$@"
