#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
entry=single
if [[ $phase == waves ]];then entry=entrypoint;ctx=20480;fi
launch "${gpu[@]}" -p 127.0.0.1:18088:8080 -v "$models/PaoAI/Qwen4-35B-A3B-PaoAI-STRIX-GGUF:/models:ro" -v "$PWD/scripts/paoai/$entry.sh:/benchmark.sh:ro" --entrypoint /bin/bash ghcr.io/guevae2/paoai-engine@sha256:4f3b7909ee9981155d5f6703ffdcba6fd907405b9a8d46eec02fa4a7d45b3039 /benchmark.sh "${QUANT:-q4}" "$ctx" "$mode"
