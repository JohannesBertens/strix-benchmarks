#!/usr/bin/env bash
# Run explicitly selected engine/phase pairs serially, e.g. gufo:speed crucible:waves.
set -euo pipefail
cd "$(dirname "$0")/../.."
d=.cache/nano-extra
mkdir -p "$d"
failed=0
for job in "$@"; do
  engine=${job%:*}
  phase=${job#*:}
  case "$engine" in gufo|libosmos|crucible) ;; *) exit 2;; esac
  args=("$phase")
  if [[ $phase == screen ]]; then args=(speed --short); fi
  if fuser /dev/kfd /dev/dri/render* || ss -ltn | grep -q ':18088 '; then
    echo "GPU or port 18088 busy" >&2
    exit 2
  fi
  file=$d/$engine-$phase-$(date -u +%Y%m%dT%H%M%SZ).log
  echo "$file"
  if ! scripts/"$engine"/benchmark.sh "${args[@]}" --nemo "$engine" >"$file" 2>&1; then
    failed=1
    tail -c 330 "$file"
  fi
done
exit "$failed"
