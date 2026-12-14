#!/usr/bin/env bash
set -euo pipefail
engine=mbufo
export ARCHIVED_MBUFO=1
cd "$(dirname "$0")/../../../.."
export PATH="$PWD/.venv/bin:$HOME/.local/bin:$PATH"
exec python3 scripts/common/benchmark.py "$engine" "$@"
