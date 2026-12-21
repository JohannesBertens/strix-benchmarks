#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
if [[ $phase == waves ]]; then slots=${SLOTS:-16}; ctx=1048576;fi
cache=0
verb=all
network=(-p 127.0.0.1:18088:8731)
case "$phase" in
  agents) cache=2; verb=engine; network=(--network none) ;;
  coding|soak|scale1|scale8) ctx=1048576 ;;
  reuse|reuse64) ctx=1048576; cache=1 ;;
esac
dir=${HALOGEN_MODELS:-$HOME/halogen-models-qwen4}
# Keep the MTP baseline independent of files auto-discovered by the image.
draft=(-e HALOGEN_DF2_FILE=none)
if [[ ${HALOGEN_DF2_FILE:-none} != none ]]; then
  [[ $mode == mtp && ( ${PLAN:-0} == 1 || -f $HALOGEN_DF2_FILE ) ]] || {
    echo 'HALOGEN_DF2_FILE requires MODE=mtp and a local drafter file' >&2
    exit 2
  }
  draft=(-v "$(realpath -m "$HALOGEN_DF2_FILE"):/draft.hgn:ro" -e HALOGEN_DF2_FILE=/draft.hgn)
fi
launch "${gpu[@]}" "${draft[@]}" "${network[@]}" -v "$dir:/models:ro" -v "$dir/tokenizer:/tokenizer:ro" \
  -e HALOGEN_ARCH=gfx1151 -e HALOGEN_CHECKPOINT=/models/qwen4-35b-a3b-ht4.hgn -e HALOGEN_TOKENIZER=/tokenizer \
  -e HALOGEN_MODEL_ID=bench -e HALOGEN_API_PORT=8731 -e HALOGEN_BIND=0.0.0.0 -e HALOGEN_PROMPT_CACHE="$cache" \
  -e HALOGEN_TEMPERATURE=0 -e HF_HUB_OFFLINE=1 -e TRANSFORMERS_VERBOSITY=error -e HALOGEN_KV_SLOTS="$slots" -e HALOGEN_CTX="$ctx" \
  "${HALOGEN_IMAGE:-ghcr.io/peonist-ai/halogen-flash-server:0.23.11}" "$verb"
