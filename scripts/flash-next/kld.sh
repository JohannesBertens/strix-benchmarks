#!/usr/bin/env bash
# Capture first and project separately so an interrupted phase can be retried alone.
set -euo pipefail
cd "$(dirname "$0")/../.."
phase=${1:?teacher, faf or score}
base=results/qwen3.8-flash-next
id=${2:?use a fresh UTC timestamp for each comparison}
[[ $id =~ ^[0-9]{8}T[0-9]{6}Z$ ]]
out=$base/kld/$id
mkdir -p "$out"
py=.venv/bin/python
exec 9>>results/.lock
flock -n 9
if [[ $phase != score ]]; then
    PYTHONPATH=scripts/common "$py" -c 'from benchmark import unoccupied; unoccupied()'
    set +e
    fuser /dev/kfd /dev/dri/render*
    rc=$?
    set -e
    [[ $rc == 1 && $(cat /sys/class/drm/card0/device/gpu_busy_percent) -le 5 ]] || exit 1
fi
model=${MODELS:-$HOME/models}
case "$phase" in
    teacher)
        snapshot=$model/Qwen/Qwen3.8-Flash-Next-812d96e1
        test ! -e "$out/teacher"
        test -f "$snapshot/model-00131-of-00131.safetensors"
        test -f .cache/kld-rocm-libs/.ready
        podman run --rm --pull=never --network=none --security-opt label=disable \
            --group-add keep-groups --device /dev/kfd --device /dev/dri --shm-size=2g \
            --entrypoint /opt/venv/bin/python \
            -v "$PWD/scripts:/work/scripts:ro" -v "$PWD/data:/work/data:ro" \
            -v "$PWD/.cache/kld-rocm-libs:/libs:ro" -v "$snapshot:/model:ro" \
            -v "$PWD/$out:/evidence" -v "$PWD/.cache/kld-rocm:/tmp/kld" \
            -e PYTHONPATH=/libs -e OMP_NUM_THREADS=8 -e HF_HUB_OFFLINE=1 -e HOME=/tmp/kld \
            -w /work ghcr.io/asf0/strix-vllm@sha256:6c9456140c29e425e4949df20e6c72ca5ac5e2243b96ac92f066136f513c99cb \
            scripts/flash-next/teacher.py /model /evidence/teacher ;;
    faf)
        pack=$model/qwen3.8-flash-next/faf
        bin=.cache/next-load/faf/build/prod/dump_logits
        test -x "$bin"
        [[ $(df -B1 --output=avail . | tail -1) -gt 120000000000 ]]
        mkdir -p "$out/work"
        mkdir "$out/work/faf"
        sha256sum "$bin" > "$out/faf-binary.sha256"
        "$bin" --weights "$pack/weights.faf" --ngram "$pack/ngram.table" --out "$out/work/faf" \
            --jsonl data/quality-v2.jsonl --yarn-factor 2 --kv q8 --gdn-precision half-u --attention-precision fast ;;
    score)
        py=.cache/kld-env/bin/python
        export OMP_NUM_THREADS=4
        test ! -e "$out/score.json"
        "$py" scripts/reference/native.py "$out/teacher/raw.jsonl" "$out/faf" --dumps "$out/work/faf"
        "$py" scripts/reference/score.py "$out/teacher/raw.jsonl" "faf=$out/faf/raw.jsonl" > "$out/score.json.part"
        mv "$out/score.json.part" "$out/score.json"
        "$py" scripts/flash-next/verify_score.py "$out" ;;
    *) exit 2 ;;
esac
