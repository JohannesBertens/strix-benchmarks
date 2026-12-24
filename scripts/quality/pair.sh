#!/usr/bin/env bash
# Run both profiles in order, preserving each launch log and capture.
set -euo pipefail
cd "$(dirname "$0")/../.."
batch=$(date -u +%Y%m%dT%H%M%SZ)
work=.cache/quality/$batch
mkdir "$work"
python=.cache/quality/env/bin/python
baseline=results/crucible/20261223T135334.648393Z
for name in nemochonk muse; do
    "$python" scripts/quality/run.py --profile "$name" | tee "$work/$name.log"
    capture=$(head -1 "$work/$name.log")
    "$python" scripts/quality/report.py --wait "$capture"
    if [[ $name == nemochonk ]]; then
        nemo=$capture
        sleep 10
    fi
done
"$python" scripts/quality/compare.py "$baseline" "$nemo" "$capture" "results/reference/$batch"
