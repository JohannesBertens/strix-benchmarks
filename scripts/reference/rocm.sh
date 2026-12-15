#!/usr/bin/env bash
# Run generate.py with the Strix Halo PyTorch build. Reserve the GPU before use.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
image=ghcr.io/asf0/strix-vllm:0.3.4
digest=sha256:6c9456140c29e425e4949df20e6c72ca5ac5e2243b96ac92f066136f513c99cb
model=${MODEL:-"$HOME/models/Qwen/Qwen4-35B-A3B-c93e56b8"}
if [[ $# -lt 1 || $1 == /* || $1 == *..* ]]; then
    echo "Usage: $0 RUN/PHASE [generate.py options, teacher paths under /evidence]" >&2
    exit 2
fi
out=$1
shift
[[ -d $model && ! -e results/reference/$out ]] || {
    echo 'Check MODEL and use a fresh output directory under results/reference.' >&2
    exit 1
}
[[ $(podman image inspect "$image" --format '{{.Digest}}') == "$digest" ]] || {
    echo "Expected $image@$digest" >&2
    exit 1
}
mkdir -p results/reference .cache/kld-rocm
exec 9>>results/.lock
flock -n 9
PYTHONPATH=scripts/common .venv/bin/python -c 'from benchmark import unoccupied; unoccupied()'
overlay=.cache/kld-rocm-libs
if [[ ! -f $overlay/.ready ]]; then
    uv pip install --python /usr/bin/python3.14 --no-deps --target "$overlay" \
        transformers==5.27.1 tokenizers==0.23.3 accelerate==1.16.0
    touch "$overlay/.ready"
fi
podman run --rm --pull=never --network=none --security-opt label=disable \
    --group-add keep-groups --device /dev/kfd --device /dev/dri --shm-size=2g \
    --entrypoint /opt/venv/bin/python \
    -v "$PWD/scripts:/work/scripts:ro" -v "$PWD/data:/work/data:ro" \
    -v "$PWD/$overlay:/libs:ro" -v "$model:/model:ro" \
    -v "$PWD/results/reference:/evidence" -v "$PWD/.cache/kld-rocm:/tmp/kld" \
    -e PYTHONPATH=/libs:/work/scripts/reference -e HF_DEACTIVATE_ASYNC_LOAD=1 \
    -e OMP_NUM_THREADS=8 -e HF_HUB_OFFLINE=1 -e HOME=/tmp/kld \
    -e KLD_IMAGE="$digest" -e KLD_COMMIT="$(git rev-parse HEAD)" \
    -w /work "$image" scripts/reference/generate.py /model "/evidence/$out" --mmap-ple "$@"
