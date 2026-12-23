#!/bin/bash
# Keep engine failures separate and continue independent runs. Use benchmark.sh for retries.
set -euo pipefail
cd "$(dirname "$0")/../.."
log=.cache/muse15/$(date -u +%Y%m%dT%H%M%SZ)
mkdir "$log"
echo "$log"
failed=0
for phase in "$@"; do
    for engine in loom libosmos llama.cpp gfx1151 strix-llama; do
        echo "$(date -u +%FT%TZ) $engine $phase"
        if ! scripts/muse/benchmark.sh "$engine" "$phase" > "$log/$engine-$phase.log" 2>&1; then
            failed=1
            tail -c 420 "$log/$engine-$phase.log"
        fi
    done
done
exit "$failed"
