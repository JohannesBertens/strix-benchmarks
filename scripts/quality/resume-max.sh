#!/usr/bin/env bash
# Use a maximum-thinking response index to schedule only missing prompts.
set -euo pipefail
cd "$(dirname "$0")/../.."
ledger=${1:?supply results/reference/BATCH/max-answers.jsonl}
[[ -s $ledger ]] || exit 1
mode=${2:---plan}
[[ $mode == --run || $mode == --plan ]] || exit 2
for profile in qwen4 nemochonk muse; do
    args=()
    while IFS= read -r run; do args+=(--reuse "$run"); done < <(
        jq -r --arg p "$profile" 'select(.profile == $p) | .run' "$ledger" | sort -u
    )
    (( ${#args[@]} )) || exit 1
    if [[ $mode == --plan ]]; then args+=(--plan); fi
    echo "$profile"
    .cache/quality/env/bin/python scripts/quality/run.py --max-thinking --jobs 2 --profile "$profile" "${args[@]}"
    if [[ $mode == --run && $profile != muse ]];then sleep 10;fi
done
