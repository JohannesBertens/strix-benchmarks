#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
[[ $phase == speed || $phase == waves ]]
if [[ $phase == waves ]]; then slots=${WAVE_MAX:?}; ctx=${NEXT_CTX:?}; fi
model=qwen3.8-flash-next
root=$models/$model/${NEXT_ENGINE:?}
case "$NEXT_ENGINE" in
  crucible)
    export CRUCIBLE_PLE_HOST=1
    if [[ $phase == speed ]]; then ctx=196608; fi
    bin=$PWD/.cache/crucible-v0.58.2
    launch "$bin/crucible" serve "$root" --no-update-check --engine "$bin/lib/libcrucible_flashnext.so" \
      --host 127.0.0.1 --port 18088 --model-id "$model" --ctx "$ctx" --prefill 4096 --memory-reserve-gib 2 --no-vision --conversation-cache-mib 0 \
      --streams "$slots" --fit off --slot-checkpoints 0 --slot-resume 0 --lookup 0 --default-thinking off ;;
  halogen)
    launch "${gpu[@]}" -p 127.0.0.1:18088:8731 -v "$root:/models:ro" -v "$root/tokenizer:/tokenizer:ro" \
      -e HALOGEN_ARCH=gfx1151 -e HALOGEN_CHECKPOINT=/models/qwen38-flash-next-ht43.hgn -e HALOGEN_TOKENIZER=/tokenizer \
      -e HALOGEN_MODEL_ID="$model" -e HALOGEN_API_PORT=8731 -e HALOGEN_BIND=0.0.0.0 -e HALOGEN_PROMPT_CACHE=0 \
      -e HALOGEN_PLD=0 -e HALOGEN_TEMPERATURE=0 -e HF_HUB_OFFLINE=1 -e HALOGEN_KV_SLOTS="$slots" -e HALOGEN_CTX="$ctx" \
      "ghcr.io/peonist-ai/halogen-flash-server@${NEXT_DIGEST:?}" all ;;
  gufo)
    launch "${gpu[@]}" --userns=keep-id:uid=1000,gid=1000 -p 127.0.0.1:18088:8080 -v "$root:/models:ro" \
      "ghcr.io/gufo-org/toolboxes/gufo-runtime@${NEXT_DIGEST:?}" gufo serve --host 0.0.0.0 --port 8080 llm \
      --model /models/UD-Q4_K_XL/Qwen3.8-Flash-Next-UD-Q4_K_XL-00001-of-00004.gguf \
      --speculative dflash2 --dflash-model /models/Qwen3.8-Flash-Next-DFlash2-Q4_K_M.gguf \
      --sessions "$slots" --context "$ctx" --served-model-name "$model" --cache-ram-bytes off ;;
  *) exit 2 ;;
esac
