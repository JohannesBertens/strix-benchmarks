#!/usr/bin/env bash
set -euo pipefail
engine=$(basename "$(cd "$(dirname "$0")" && pwd)")
cd "$(dirname "$0")/../.."
export PATH="$PWD/.venv/bin:$HOME/.local/bin:$PATH"
exec python3 scripts/common/benchmark.py "$engine" "$@"
