#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
root=$models/nemochonk
case "${NEMO_PROFILE:?}" in
  loom-q8|loom-q4)
    launch loom-serve --model="$root/$NEMO_PROFILE/model.json" --preset=chat-1m \
      '--device=amdgpu://?completion_spin_ns=4294967295' --pool_backing=elastic \
      --memory_bytes=110000000000 --workers=8 --listen=127.0.0.1:18088 ;;
  faf)
    launch "${gpu[@]}" --security-opt seccomp=unconfined -p 127.0.0.1:18088:5300 \
      -v "$root/faf:/models/NemoChonk-Nano-95B-A7B-Preview-faf:rw" \
      -v "$PWD/scripts/nemochonk/faf.conf:/tmp/nano.conf:ro" \
      ghcr.io/cheblan/faf@sha256:504df930a3005844c846efd9641e47f55e6f8b59c99e11c18294cf42a067d85e \
      --config /tmp/nano.conf ;;
  *) exit 2 ;;
esac
