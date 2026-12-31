#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
root=$models/nemochonk
model=mistralai/NemoChonk-Nano-95B-A7B-Preview
case "${NEMO_PROFILE:?}" in
  crucible)
    bin=${CRUCIBLE_BIN:-$PWD/.cache/crucible-v0.51.2}
    opts=()
    if [[ ${VERSION:-} == 0.63.0 ]]; then
      opts+=(--session-replay 0 --prefill-checkpoint-interval 0 --log-prefix-cache)
    fi
    export CRUCIBLE_EXACT=0
    launch "$bin/crucible" serve "$root/source" --no-update-check --engine "$bin/lib/libcrucible_nemochonk.so" \
      --host 127.0.0.1 --port 18088 --model-id "$model" --ctx 262144 --conversation-cache-mib 0 --streams 4 --fit off "${opts[@]}" ;;
  libosmos)
    bin=$PWD/.cache/libosmos-0355/bin
    cfg=${OUT:-$PWD/.cache/nano-extra}/work/osmos.json
    if [[ ${PLAN:-0} != 1 ]]; then
      mkdir -p "$(dirname "$cfg")"
      python3 - "$root/libosmos/nemochonk-nano/osmos.json" "$cfg" "$model" <<'PYOS'
import json,sys
source,target,name=sys.argv[1:]
cfg=json.load(open(source))
cfg.update(served_name=name,max_context=262144,max_tokens=4096,parallel=4)
cfg.setdefault("slots",{})["keep"]=False
with open(target,"x") as f: json.dump(cfg,f)
PYOS
      cd "$bin/.."
    fi
    launch "$bin/osmos-api" --config "$cfg" --host 127.0.0.1 --port 18088 --engine "$bin/osmos-serve" ;;
  gufo)
    launch "${gpu[@]}" --userns=keep-id:uid=1000,gid=1000 -p 127.0.0.1:18088:8080 \
      -v "$root/loom-q4/parameter:/models:ro" ghcr.io/gufo-org/toolboxes/gufo-runtime:0.44.0 \
      gufo serve --host 0.0.0.0 --port 8080 llm --model "/models/UD-Q4_K_XL/${model#*/}-UD-Q4_K_XL-00001-of-00002.gguf" \
      --speculative mtp --mtp-model "/models/mtp-${model#*/}-Q8_0.gguf" --sessions 4 --context 262144 --served-model-name "$model" --cache-ram-bytes off ;;
  loom-q8|loom-q4|ciru-masterclass|ciru-crown)
    server=loom-serve
    preset=chat-1m
    memory=110000000000
    if [[ $NEMO_PROFILE == ciru-* ]]; then
      [[ $phase == speed ]] || exit 2
      server=$PWD/.cache/loom-ciru5/bin/loom-serve
      preset=${NEMO_PROFILE#ciru-}-dsa-mtp2-1m-c8
      memory=104000000000
      if [[ $NEMO_PROFILE == ciru-crown ]]; then memory=105000000000; fi
    fi
    package=$root/$NEMO_PROFILE
    if [[ $phase == speed || $phase == waves ]]; then
      cold=${OUT:-$PWD/results/nemochonk/$NEMO_PROFILE/manual-$$}/package
      if [[ ${PLAN:-0} == 1 ]]; then
        echo "Temporary $preset card for $NEMO_PROFILE: prefix_cache_capacity=0 session_cache_capacity=0"
      else
        python3 scripts/nemochonk/prepare.py "$package" "$cold" "$preset"
      fi
      package=$cold
    fi
    launch "$server" --model="$package/model.json" --preset="$preset" \
      '--device=amdgpu://?completion_spin_ns=4294967295' --pool_backing=elastic \
      --memory_bytes="$memory" --workers=8 --listen=127.0.0.1:18088 ;;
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
