#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
weights
draft
if [[ $phase == waves && ${WAVE_MAX:-16} == 8 ]]; then
  slots=8
  if [[ ${WAVE_PROFILE:-} =~ ^(32k|control)$ ]]; then ctx=36864; fi
fi
if [[ ${VERSION:-} == 0.40.0 ]]; then
  file=unsloth/Qwen4-35B-A3B-GGUF/$q/Qwen4-35B-A3B-$q-00001-of-00002.gguf
  if [[ $mode == ar ]]; then spec=();fi
fi
launch "${gpu[@]}" --userns=keep-id:uid=1000,gid=1000 -p 127.0.0.1:18088:8080 -v "$models:/models:ro" "ghcr.io/gufo-org/toolboxes/gufo-runtime:${VERSION:-0.43.0}" gufo serve --host 0.0.0.0 --port 8080 llm --model "/models/$file" --sessions "$slots" --context "$ctx" --served-model-name bench --cache-ram-bytes off "${spec[@]}"
