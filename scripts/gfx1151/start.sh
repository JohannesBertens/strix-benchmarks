#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
weights
llama_draft
if [[ $mode == mtp ]]; then
  spec=(-md "$models/unsloth/Qwen4-35B-A3B-GGUF/MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf"
        -ngld 99 --spec-type draft-mtp --spec-draft-n-max 2)
fi
launch "$PWD/.cache/gfx1151-59b71652/build-hip/bin/llama-server" -m "$models/$file" -ngl 99 -fa on -c "$((ctx*slots))" -np "$slots" -b 8192 -ub 4096 --temp 0 --host 127.0.0.1 --port 18088 -a bench "${spec[@]}"
