#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
weights
spec=()
case "$mode" in ar) ;; mtp) spec=(--spec-type draft-mtp) ;; *) exit 2;; esac
launch "${LLAMA_SERVER:-$PWD/.cache/llama-v1.2.0/build-hip/bin/llama-server}" -m "$models/$file" -ngl 99 -fa on -c "$((ctx*slots))" -np "$slots" -b 4096 -ub 4096 --temp 0 --host 127.0.0.1 --port 18088 -a bench "${spec[@]}"
