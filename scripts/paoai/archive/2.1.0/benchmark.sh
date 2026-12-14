#!/usr/bin/env bash
set -eu
export VERSION=2.1.0 PAOAI_IMAGE=ghcr.io/guevae2/paoai-engine@sha256:4f3b7909ee9981155d5f6703ffdcba6fd907405b9a8d46eec02fa4a7d45b3039
exec "$(dirname "$0")/../../benchmark.sh" "$@"
