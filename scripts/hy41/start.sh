#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
[[ $phase == speed ]]
bin=$PWD/.cache/warpgrid/src
launch "$bin/warpgrid" --model "$models/hy41/fitq2" --served-model-name Hy4.1-flash-FITQ2 \
  --host 127.0.0.1 --port 18088 --max-slots 4 --max-seq 262144 --max-chunk 2048 \
  --kv-dtype fp8 --draft-k 4 --reserve-answer-tokens 128 --dry-multiplier 0.0
