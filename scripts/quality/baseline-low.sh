#!/usr/bin/env bash
# Full paired runs. Resume a batch by passing its original .cache/quality directory.
set -euo pipefail
cd "$(dirname "$0")/../.."
work=${1:-.cache/quality/$(date -u +%Y%m%dT%H%M%SZ)}
batch=${work##*/}
[[ $batch =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || exit 2
mkdir -p "$work"
echo "$work"
python=.cache/quality/env/bin/python
captures=()
for round in baseline low; do
    for model in qwen4 nemochonk muse; do
        log=$work/$round-$model.log
        args=(--profile "$model" --jobs 2)
        if [[ $round == low ]]; then args+=(--low-unlimited); fi
        capture=''
        if [[ -s $log ]]; then
            capture=$(head -1 "$log")
            case $(jq -r '.phases.quality' "$capture/run.json") in
                complete) ;;
                failed)
                    args+=(--retry "$capture")
                    mv "$log" "$log.${capture##*/}"
                    capture=''
                    ;;
                *) exit 1 ;;
            esac
        fi
        if [[ -z $capture ]]; then
            "$python" scripts/quality/run.py "${args[@]}" | tee "$log"
            capture=$(head -1 "$log")
            sleep 10
        fi
        "$python" scripts/quality/report.py --wait "$capture"
        captures+=("$capture")
        if [[ ! -e $capture/quality/batching.json ]]; then
            "$python" scripts/quality/batching.py "$capture" > "$capture/quality/batching.json"
        fi
    done
done
"$python" scripts/quality/paired.py "${captures[@]}" "results/reference/$batch"
