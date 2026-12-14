#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
entry=single
if [[ $phase == waves ]];then entry=entrypoint;ctx=20480;fi
launch "${gpu[@]}" -p 127.0.0.1:18088:8080 -v "$models/PaoAI/Qwen4-35B-A3B-PaoAI-STRIX-GGUF:/models:ro" -v "$PWD/scripts/paoai/$entry.sh:/benchmark.sh:ro" --entrypoint /bin/bash "${PAOAI_IMAGE:-ghcr.io/guevae2/paoai-engine@sha256:076762c8193fa1ef455974db2bcacbc830b7d2e216a40ea91c56d5a91211eeea}" /benchmark.sh "${QUANT:-q4}" "$ctx" "$mode"
