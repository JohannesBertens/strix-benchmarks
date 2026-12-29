#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
[[ $phase == speed || ( $phase == waves && ( $ALT_PROFILE == faf || $ALT_PROFILE == hy-osmos || $ALT_PROFILE == ds-loom ) ) ]]
base=$PWD/.cache/next3
case ${ALT_PROFILE:?} in
  hy-osmos)
    bin=$base/libosmos/bin
    cfg=$models/osmos/hy4.1-flash/osmos.json
    if [[ ${PLAN:-0} != 1 ]]; then
      parallel=1; context=262144
      if [[ $phase == waves ]]; then parallel=4; context=32768; fi
      jq -e --argjson n "$parallel" --argjson ctx "$context" '.served_name="hy4.1-flash" | .parallel=$n | .max_context=$ctx | .slots.keep=false | select(.drafter and .picks)' "$cfg" > "$OUT/config.json"
    fi
    launch "$bin/osmos-api" --config "${OUT:-.}/config.json" --port 18088 --host 127.0.0.1 --engine "$bin/osmos-serve" ;;
  faf)
    if [[ $phase == waves ]]; then slots=${WAVE_MAX:?}; ctx=${NEXT_CTX:?}; fi
    pack=$models/qwen3.8-flash-next/faf
    launch "$base/rpm/usr/bin/faf-server" --config "$base/rpm/etc/faf/faf-server.qwen3.8-flash-next.conf" \
      --weights "$pack/weights.faf" --ngram "$pack/ngram.table" --tokenizer "$pack/tokenizer.json" \
      --host 127.0.0.1 --port 18088 --model-id qwen3.8-flash-next --capacity "$ctx" --total-capacity "$((slots*ctx))" \
      --total-slots "$slots" --prefix-index off --prompt-cache off --vision off --uncensor off ;;
  ds-loom)
    export BUILD_DIR=$base/DeepSeek-V4.1-Flash-1214-Strix-Halo-loom/build-target
    if [[ $phase == waves ]]; then export BUILD_DIR=$BUILD_DIR-waves; fi
    export PREPARE=0 FOREGROUND=1 HOST=127.0.0.1 PORT=18088
    export LOG_DIR=$PWD/${OUT:-.} MEMORY_BYTES=118000000000 MIN_FREE_GIB=107
    export MEMGUARD_FLOOR_GIB=2 MEMGUARD_HARD_GIB=1.5
    launch bash "$base/DeepSeek-V4.1-Flash-1214-Strix-Halo-loom/start.sh" ;;
  *) exit 2 ;;
esac
