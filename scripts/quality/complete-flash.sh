#!/usr/bin/env bash
# Expand one verified light suite. A failed expansion can itself be the next source.
set -euo pipefail
cd "$(dirname "$0")/../.."
source_run=${1:?supply a completed light capture or a failed expansion}
profile=$(jq -er .profile "$source_run/run.json")
case "$profile" in
  fitq2) jobs=2 ;;
  masterclass|htr-155) jobs=1 ;;
  *) exit 2 ;;
esac
py=.cache/quality/env/bin/python
args=(scripts/quality/run.py --profile "$profile" --bounded --jobs "$jobs")
case $(jq -er .phases.quality "$source_run/run.json") in
  complete)
    jq -e '.selection=="strix-light-v1/0"' "$source_run/run.json" >/dev/null
    args+=(--reuse "$source_run") ;;
  failed)
    jq -e '.selection==null and .light_source!=null' "$source_run/run.json" >/dev/null
    args+=(--reuse "$(jq -er .light_source "$source_run/run.json")" --retry "$source_run") ;;
  *) exit 2 ;;
esac
case ${2:---plan} in
  --plan) exec "$py" "${args[@]}" --plan ;;
  --run) ;;
  *) exit 2 ;;
esac
work=.cache/quality/$(date -u +%Y%m%dT%H%M%SZ)
mkdir "$work"
echo "$work"
"$py" "${args[@]}" | tee "$work/$profile.log"
capture=$(head -1 "$work/$profile.log")
jq -e '.phases.quality=="complete"' "$capture/run.json" >/dev/null
"$py" scripts/quality/batching.py "$capture" > "$capture/quality/batching.json"
"$py" scripts/quality/flash_report.py "$capture" "results/reference/${work##*/}"
