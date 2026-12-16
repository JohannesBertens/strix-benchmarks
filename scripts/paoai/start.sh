#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
entry=single
if [[ $phase == waves ]];then entry=entrypoint;ctx=20480;fi
launch "${gpu[@]}" -p 127.0.0.1:18088:8080 -v "$models/PaoAI/Qwen4-35B-A3B-PaoAI-STRIX-GGUF:/models:ro" -v "$PWD/scripts/paoai/$entry.sh:/benchmark.sh:ro" --entrypoint /bin/bash "${PAOAI_IMAGE:-$(cat scripts/paoai/image.txt)}" /benchmark.sh "${QUANT:-q4}" "$ctx" "$mode"
