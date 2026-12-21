#!/usr/bin/env bash
# Full HT4 publication runs. Keep each capture separate for phase-only retries.
set -euo pipefail
cd "$(dirname "$0")/../.."
logs=${HT4_LOGS:-.cache/ht4}
mkdir -p "$logs"
draft=${HALOGEN_DF2_FILE:-$PWD/.cache/screen/qwen4-35b-a3b-dflash2-mixed.hgn}
unset HALOGEN_DF2_FILE WAVE_MAX WAVE_PROFILE SLOTS
[[ -f $draft ]] || { echo "Missing mixed drafter $draft" >&2; exit 1; }
capture() {
  local name=$1 phase=$2
  shift 2
  if [[ -n ${ONLY:-} && $name != "$ONLY" ]]; then return; fi
  local log="$logs/$name.log"
  if [[ -f $log ]]; then
    echo "$log already exists. Use a new HT4_LOGS directory." >&2
    exit 1
  fi
  echo "$name $(date -u +%T)"
  env "$@" scripts/halogen/benchmark.sh "$phase" >"$log" 2>&1
}
export MODE=mtp
capture mixed-speed speed HALOGEN_DF2_FILE="$draft"
capture independent waves HALOGEN_DF2_FILE="$draft"
capture mtp-speed speed
capture ar-speed speed MODE=ar
capture mtp-independent waves
capture ar-independent waves MODE=ar
capture mtp-agents agents
capture ar-agents agents MODE=ar
export WAVE_MAX=8
for repeat in 1 2 3; do
  for workload in control chat 32k; do
    options=()
    if [[ $workload != chat ]]; then options+=(WAVE_PROFILE="$workload"); fi
    capture "ar-$workload-$repeat" waves MODE=ar "${options[@]}"
    capture "mtp-$workload-$repeat" waves "${options[@]}"
    capture "mixed-$workload-$repeat" waves HALOGEN_DF2_FILE="$draft" "${options[@]}"
  done
done
