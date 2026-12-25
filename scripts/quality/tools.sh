#!/usr/bin/env bash
# Run each tool suite with its own clean server and the matched quality profile.
set -euo pipefail
cd "$(dirname "$0")/../.."
work=${1:?supply .cache/quality/BATCH}
batch=${work##*/}
[[ $batch =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || exit 2
out=results/reference/$batch
python=.cache/quality/teb/bin/python
captures=()
for round in baseline low; do
    for model in qwen4 nemochonk muse; do
        source_run=$(head -1 "$work/$round-$model.log")
        log=$work/tools-$round-$model.log
        capture=''
        if [[ -s $log ]]; then
            capture=$(head -1 "$log")
            if [[ $(jq -r '.phases.tools' "$capture/run.json") != complete ]]; then
                mv "$log" "$log.${capture##*/}"
                capture=''
            fi
        fi
        if [[ -z $capture ]];then
            "$python" scripts/quality/tools.py "$source_run" "$round" "$model" | tee "$log"
            capture=$(head -1 "$log")
            sleep 10
        fi
        captures+=("$capture")
    done
done
"$python" scripts/quality/tool_report.py "${captures[@]}" "$out"
