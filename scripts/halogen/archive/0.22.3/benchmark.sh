#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export VERSION=0.22.3
export HALOGEN_IMAGE=ghcr.io/peonist-ai/halogen-flash-server:0.22.3 SLOTS=8
exec "$here/../../benchmark.sh" "$@"
