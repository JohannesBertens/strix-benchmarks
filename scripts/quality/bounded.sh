#!/usr/bin/env bash
# Default to a GPU-free projection. Keep historical protocols independently runnable.
set -euo pipefail
cd "$(dirname "$0")/../.."
case ${1:---plan} in
    --plan) exec python3 scripts/quality/project.py ;;
    --run) work=.cache/quality/$(date -u +%Y%m%dT%H%M%SZ); mkdir "$work"; touch "$work/bounded" ;;
    --resume) work=${2:?supply .cache/quality/BATCH}; test -f "$work/bounded" ;;
    *) echo "Use --plan, --run or --resume .cache/quality/BATCH" >&2; exit 2 ;;
esac
py=.cache/quality/env/bin/python
teb=.cache/quality/teb/bin/python
"$teb" -c 'import tool_eval_bench as t; assert t.__version__=="3.3.0"'
echo "$work"
quality=()
tools=()
for model in qwen4 nemochonk muse; do
    for phase in quality tools; do
        log=$work/$phase-$model.log
        retry=()
        capture=''
        if [[ -s $log ]]; then
            capture=$(head -1 "$log")
            case $(jq -r --arg p "$phase" '.phases[$p]' "$capture/run.json") in
                complete) ;;
                failed)
                    if [[ $phase == quality ]]; then retry=(--retry "$capture"); fi
                    mv "$log" "$log.${capture##*/}"
                    capture=''
                    ;;
                *) exit 1 ;;
            esac
        fi
        if [[ -z $capture ]]; then
            if [[ $phase == quality ]]; then
                "$py" scripts/quality/run.py --profile "$model" --bounded --jobs 2 "${retry[@]}" | tee "$log"
            else
                "$teb" scripts/quality/tools.py "$source_run" bounded "$model" | tee "$log"
            fi
            capture=$(head -1 "$log")
            sleep 10
        fi
        if [[ $phase == quality ]]; then
            source_run=$capture
            "$py" scripts/quality/report.py --wait "$capture"
            "$py" scripts/quality/batching.py "$capture" > "$capture/quality/batching.json"
            quality+=("$capture")
        else
            tools+=("$capture")
        fi
    done
done
"$py" scripts/quality/bounded_report.py "${quality[@]}" "${tools[@]}" "results/reference/${work##*/}"
