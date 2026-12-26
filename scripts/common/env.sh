#!/usr/bin/env bash
# Shared by the foreground launchers. All paths are relative to the project root.
set -euo pipefail
launcher=$(realpath "$0")
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
phase=${1:-speed}
mode=${MODE:-ar}
if [[ $phase == --plan ]];then PLAN=1;phase=${2:-speed};fi
case "$mode" in
  ar|mtp) ;;
  auto) case "$launcher" in */loom/*|*/superroc/*) ;; *) exit 2;; esac ;;
  dflash2) case "$launcher" in */muse/*|*/gufo/*|*/crucible/*|*/mbufo/*|*/loom/*|*/flash-next/*|*/snailgufo/*|*/llama.cpp/*|*/gfx1151/*|*/hon6/*|*/strix-llama/*) ;; *) exit 2;; esac ;;
  *) echo "Unsupported MODE: $mode" >&2;exit 2 ;;
esac
ctx=262144
slots=1
case "$phase" in
  speed|kld) ;;
  tasks) [[ $launcher == */nemochonk/start.sh ]] || exit 2 ;;
  needle) case "$launcher" in
      */gufo/*|*/halogen/*|*/loom/*|*/paoai/*|*/libosmos/*|*/libstrix/*|*/fastasfuck/*) ctx=1048576 ;;
      */mbufo/*) ctx=262144 ;;
      *) exit 2 ;;
    esac ;;
  agents) ctx=65536; slots=4 ;;
  waves) ctx=5120; slots=16 ;;
  coding|soak|reuse) ctx=36864; slots=8 ;;
  reuse64) ctx=69632; slots=8 ;;
  scale1|scale8) ctx=266240; slots=8 ;;
  *) echo "Use speed, waves or kld" >&2; exit 2 ;;
esac
export PATH="$PWD/.venv/bin:$HOME/.local/bin:$PATH"
gpu=(podman run --rm --cgroups=disabled --security-opt label=disable --device /dev/kfd --device /dev/dri --group-add keep-groups --ulimit memlock=-1)
if [[ -n ${OUT:-} ]]; then gpu+=(--cidfile "$OUT/cid"); fi
models=${MODELS:-$HOME/models}
launch() {
  if [[ ${PLAN:-0} == 1 ]]; then printf '%q ' "$@"; echo; exit; fi
  exec "$@"
}
weights() {
  case "${QUANT:-q4}" in
    q4) q=UD-Q4_K_XL ;;
    q8) q=Q8_0 ;;
    ud8) q=UD-Q8_K_XL ;;
    *) exit 2 ;;
  esac
  file=unsloth-400b9113/$q/Qwen4-35B-A3B-$q-00001-of-00002.gguf
  if [[ $q == UD-Q8_K_XL ]]; then file=unsloth/Qwen4-35B-A3B-GGUF/$q/Qwen4-35B-A3B-$q-00001-of-00002.gguf;fi
}
draft() {
  case "$mode" in
    ar) spec=(--speculative off) ;;
    mtp) spec=(--speculative mtp) ;;
    dflash2) spec=(--speculative dflash2 --dflash-model /models/gufo-dflash2/Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf) ;;
    *) exit 2 ;;
  esac
}
llama_draft() {
  case "$mode" in
    ar) spec=() ;;
    mtp) spec=(--spec-type draft-mtp) ;;
    dflash2)
      spec=(-md "$models/gufo-dflash2/Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf"
            -ngld 99 --spec-type draft-dflash2 --spec-draft-n-max 7) ;;
    *) exit 2 ;;
  esac
}
