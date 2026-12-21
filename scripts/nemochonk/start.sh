#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
root=$models/nemochonk
case "${NEMO_PROFILE:?}" in
  loom-q8|loom-q4)
    package=$root/$NEMO_PROFILE
    if [[ $phase == speed ]]; then
      cold=${OUT:-$PWD/results/nemochonk/$NEMO_PROFILE/manual-$$}/package
      if [[ ${PLAN:-0} == 1 ]]; then
        echo "Temporary chat-1m card for $NEMO_PROFILE: prefix_cache_capacity=0 session_cache_capacity=0"
      else
        python3 scripts/nemochonk/prepare.py "$package" "$cold"
      fi
      package=$cold
    fi
    launch loom-serve --model="$package/model.json" --preset=chat-1m \
      '--device=amdgpu://?completion_spin_ns=4294967295' --pool_backing=elastic \
      --memory_bytes=110000000000 --workers=8 --listen=127.0.0.1:18088 ;;
  faf)
    # FAF 2.1.1 publishes GPU prefixes at page-aligned chunk boundaries
    # even with disk caching off. Keep the six speed prompts cold.
    extra=()
    if [[ $phase == speed ]]; then extra=(--chunk 8191); fi
    launch "${gpu[@]}" --security-opt seccomp=unconfined -p 127.0.0.1:18088:5300 \
      -v "$root/faf:/models/NemoChonk-Nano-95B-A7B-Preview-faf:rw" \
      -v "$PWD/scripts/nemochonk/faf.conf:/tmp/nano.conf:ro" \
      ghcr.io/cheblan/faf@sha256:504df930a3005844c846efd9641e47f55e6f8b59c99e11c18294cf42a067d85e \
      --config /tmp/nano.conf "${extra[@]}" ;;
  *) exit 2 ;;
esac
