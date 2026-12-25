#!/usr/bin/env bash
# Maximum supported effort, one server with two requests at a time.
set -euo pipefail
cd "$(dirname "$0")/../.."
batch=$(date -u +%Y%m%dT%H%M%SZ)
work=.cache/quality/$batch
mkdir "$work"
python=.cache/quality/env/bin/python
captures=()
echo "$work"
for name in qwen4 nemochonk muse; do
    retry=()
    if [[ $name == qwen4 && -n ${QWEN_RETRY:-} ]]; then retry=(--retry "$QWEN_RETRY"); fi
    "$python" scripts/quality/run.py --max-thinking --misses --jobs 2 --profile "$name" "${retry[@]}" | tee "$work/$name.log"
    capture=$(head -1 "$work/$name.log")
    "$python" scripts/quality/report.py --wait "$capture"
    captures+=("$capture")
    "$python" scripts/quality/batching.py "$capture" > "$capture/quality/batching.json"
    if [[ $name != muse ]]; then sleep 10; fi
done
"$python" scripts/quality/delta.py "${captures[@]}" "results/reference/$batch"
sources=()
if [[ -n ${QWEN_RETRY:-} ]]; then sources+=("$QWEN_RETRY"); fi
"$python" scripts/quality/ledger.py "results/reference/$batch/max-answers.jsonl" "${sources[@]}" "${captures[@]}"
