#!/bin/bash
set -euo pipefail
root=${MODELS:-$HOME/models}/muse-glimmer-1.5/source
image=ghcr.io/asf0/strix-vllm:0.3.4
[[ $(podman image inspect "$image" --format '{{.Digest}}') == sha256:6c9456140c29e425e4949df20e6c72ca5ac5e2243b96ac92f066136f513c99cb ]]
exec 9>>results/.lock
flock -n 9
mkdir -p .cache/muse15/reference .cache/kld-rocm
checksums=$PWD/scripts/muse/checksums
(cd "$root"; sha256sum -c "$checksums")
for phase in "$@"; do
    PYTHONPATH=scripts/muse .venv/bin/python -c 'from driver import idle; idle()'
    podman run --rm --pull=never --network=none --security-opt label=disable \
    --group-add keep-groups --device /dev/kfd --device /dev/dri --shm-size=2g \
    --entrypoint /opt/venv/bin/python -v "$PWD/scripts:/work/scripts:ro" -v "$PWD/data:/work/data:ro" \
    -v "$PWD/.cache/kld-rocm-libs:/libs:ro" -v "$root:/model:ro" \
    -v "$PWD/.cache/muse15/reference:/evidence" -v "$PWD/.cache/kld-rocm:/tmp/kld" \
    -e PYTHONPATH=/libs:/work/scripts/reference -e HF_DEACTIVATE_ASYNC_LOAD=1 \
    -e OMP_NUM_THREADS=8 -e HF_HUB_OFFLINE=1 -e HOME=/tmp/kld \
    -w /work "$image" scripts/muse/teacher.py "$phase"
done
