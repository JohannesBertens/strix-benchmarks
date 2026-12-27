#!/usr/bin/env bash
# Run only after exporting a complete HTR speed capture.
set -euo pipefail
cd "$(dirname "$0")/../.."
py=.cache/quality/env/bin/python
teb=.cache/quality/teb/bin/python
test -x "$py" && test -x "$teb" || exit 1
test -s results/deepseek-1214/speed.json
args=(scripts/quality/run.py --profile htr-155 --bounded --light --jobs 1)
case ${1:---plan} in
  --plan) exec "$py" "${args[@]}" --plan ;;
  --run) work=.cache/quality/$(date -u +%Y%m%dT%H%M%SZ); mkdir "$work"; touch "$work/htr" ;;
  --resume) work=${2:?supply .cache/quality/BATCH}; test -f "$work/htr" ;;
  *) exit 2 ;;
esac
echo "$work"
dest=results/reference/${work##*/}
for phase in quality tools; do
    log=$work/$phase.log
    if [[ -s $log ]]; then
        capture=$(head -1 "$log")
        status=$(jq -er --arg p "$phase" '.phases[$p]' "$capture/run.json")
        case $status in
            complete) ;;
            failed)
                if [[ $phase == quality ]]; then args+=(--retry "$capture"); fi
                mv "$log" "$log.${capture##*/}" ;;
            *) exit 1 ;;
        esac
    fi
    if [[ ! -s $log ]]; then
        if [[ $phase == quality ]]; then
            "$py" "${args[@]}" | tee "$log"
        else
            "$teb" scripts/quality/flash_tools.py htr-155 | tee "$log"
        fi
        capture=$(head -1 "$log")
        test "$(jq -er --arg p "$phase" '.phases[$p]' "$capture/run.json")" = complete
        sleep 15
    fi
    if [[ $phase == quality ]]; then
        if [[ ! -s $capture/quality/batching.json ]]; then
            "$py" scripts/quality/batching.py "$capture" > "$capture/quality/batching.json"
        fi
        if [[ ! -s $dest/answers.jsonl ]]; then
            "$py" scripts/quality/flash_report.py "$capture" "$dest"
        fi
    elif [[ ! -s $dest/tools.json ]]; then
        "$teb" scripts/quality/tool_report.py --flash "$capture" "$dest"
    fi
done
