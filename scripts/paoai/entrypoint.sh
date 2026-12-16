#!/bin/bash
set -eo pipefail
source /opt/paoai/profiles.sh
tier="$1"
context="$2"
mode="$3"
case "$tier:$mode" in
  q4:ar|q8:ar|q4:mtp|q8:mtp) ;;
  *) exit 2 ;;
esac
[[ "$context" == 20480 ]] || exit 2
if [[ "$tier" == q4 ]]; then model_suffix=Q4; else model_suffix=Q8; fi
model="/models/Qwen4-35B-A3B-STRIX-${model_suffix}-1.0.gguf"
ple="/models/Qwen4-35B-A3B-PaoAI-PLE-Q8_0.gguf"
alias_name="${model##*/}"
alias_name="${alias_name%.gguf}"
args=()
skip=0
for arg in "${ENGINE_35B_ARGS[@]}"; do
  if (( skip )); then skip=0; continue; fi
  case "$arg" in
    --spec-type|--spec-draft-n-max|--spec-draft-mtp-vocab|--spec-draft-sampling)
      if [[ "$mode" == ar ]]; then skip=1; continue; fi ;;
    --parallel) skip=1; continue ;;
    @MODEL@) arg="$model" ;;
    @KV@) arg=f16 ;;
    @LZM@) arg=on-direct ;;
    @PLE@) arg="$ple" ;;
    @CTX@) arg="$context" ;;
    @ALIAS@) arg="$alias_name" ;;
    @HOST@) arg=0.0.0.0 ;;
    @PORT@) arg=8080 ;;
    @CORS@) arg=localhost ;;
  esac
  args+=("$arg")
done
args+=(--parallel 4 --kv-unified --kv-unified-per-slot 5000 --no-cache-idle-slots --metrics)
if [[ "$mode" == ar ]]; then args+=(--spec-type none); else args+=(--spec-type draft-mtp --spec-draft-n-max 2 --spec-draft-mtp-vocab 65536 --spec-draft-sampling probabilistic); fi
printf 'benchmark mode=%s tier=%s context=%s copy-lookup=off\n' "$mode" "$tier" "$context"
printf 'engine argv:'
printf ' %q' "$ENGINE_35B_BIN" "${args[@]}"
printf '\n'
if [[ "${4:-}" == --dry-run ]]; then exit 0; fi
[[ -s "$model" && -s "$ple" ]] || exit 2
exec env "${ENGINE_35B_GPU_ENV[@]}" PAOAI_SPEC_COPY_LOOKUP=0 "$ENGINE_35B_BIN" "${args[@]}"
