#!/usr/bin/env bash
# One managed server at a time. Preserve failed attempts and reuse graded rows.
set -euo pipefail
cd "$(dirname "$0")/../.."
py=.cache/quality/env/bin/python
profiles=(halogen fitq2 masterclass)
case ${1:---plan} in
  --plan) ;;
  --run) work=.cache/quality/$(date -u +%Y%m%dT%H%M%SZ); mkdir "$work"; touch "$work/flash" ;;
  --resume) work=${2:?supply .cache/quality/BATCH}; test -f "$work/flash" ;;
  *) exit 2 ;;
esac
captures=()
echo "${work:-plan}"
for profile in "${profiles[@]}"; do
    jobs=1
    if [[ $profile == fitq2 ]]; then jobs=2; fi
    args=(scripts/quality/run.py --profile "$profile" --bounded --jobs "$jobs")
    if [[ -n ${work:-} && -f $work/light-$profile ]]; then
        args+=(--light)
    fi
    if [[ ${1:---plan} == --plan ]]; then
        "$py" "${args[@]}" --plan
        continue
    fi
    log=$work/$profile.log
    capture=''
    if [[ -s $log ]]; then
        capture=$(head -1 "$log")
        case $(jq -er '.phases.quality' "$capture/run.json") in
            complete) ;;
            failed)
                args+=(--retry "$capture")
                mv "$log" "$log.${capture##*/}"
                capture='' ;;
            *) exit 1 ;;
        esac
    fi
    if [[ -z $capture ]]; then
        "$py" "${args[@]}" | tee "$log"
        capture=$(head -1 "$log")
        sleep 15
    fi
    test "$(jq -er '.phases.quality' "$capture/run.json")" = complete
    if [[ ! -s $capture/quality/batching.json ]]; then
        "$py" scripts/quality/batching.py "$capture" > "$capture/quality/batching.json"
    fi
    captures+=("$capture")
done
if [[ -n ${work:-} ]]; then
    "$py" scripts/quality/flash_report.py "${captures[@]}" "results/reference/${work##*/}"
fi
