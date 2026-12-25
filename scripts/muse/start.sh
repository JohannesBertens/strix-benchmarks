#!/usr/bin/env bash
source "$(dirname "$0")/../common/env.sh"
root=$models/muse-glimmer-1.5/loom
if [[ $phase == speed ]]; then ctx=262144; slots=${QUALITY_SLOTS:-1}; elif [[ $MUSE_ENGINE == loom ]]; then slots=4; else slots=16; fi
if [[ $MUSE_ENGINE == loom ]]; then
    pkg=${OUT:-$PWD/.cache/muse15/plan}/package
    if [[ ${PLAN:-0} != 1 ]]; then
        python3 scripts/muse/prepare.py "$root" "$pkg" "$slots"
    fi
    launch loom-serve --model="$pkg/model.json" --preset=chat \
        '--device=amdgpu://?completion_spin_ns=4294967295' --pool_backing=elastic --memory_bytes=110000000000 \
        --workers=8 --listen=127.0.0.1:18088
fi
if [[ $MUSE_ENGINE == libosmos ]]; then
    src=$PWD/.cache/libosmos-0343
    cfg=$PWD/${OUT:-.cache/muse15}/work/osmos.json
    if [[ ${PLAN:-0} != 1 ]]; then
        mkdir -p "$(dirname "$cfg")"
        python3 - "$models/muse-glimmer-1.5/osmos/muse-glimmer-1.5/osmos.json" "$cfg" "$slots" <<'PYOS'
import json,sys
source,target,slots=sys.argv[1:]
cfg=json.load(open(source))
cfg.update(served_name="meta-models/Muse-Glimmer-1.5-30B",max_context=262144,max_tokens=4096,parallel=int(slots))
cfg.setdefault("slots",{})["keep"]=False
with open(target,"x") as f: json.dump(cfg,f)
PYOS
        cd "$src"
    fi
    launch "$src/bin/osmos-api" --config "$cfg" --port 18088 --host 127.0.0.1 --engine "$src/bin/osmos-serve"
fi
spec=()
if [[ $mode == dflash2 ]]; then
    spec=(-md "$root/parameter/dflash-Muse-Glimmer-1.5-30B-Q4_K_M.gguf" -ngld 99 --spec-type draft-dflash2 --spec-draft-n-max 7)
fi
launch "$MUSE_SRC/build-hip/bin/llama-server" -m "$root/parameter/Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf" \
    -ngl 99 -fa on -c "$((ctx*slots))" -np "$slots" -b 4096 -ub 4096 --temp 0 \
    --host 127.0.0.1 --port 18088 -a meta-models/Muse-Glimmer-1.5-30B \
    --no-cache-prompt --cache-ram 0 --no-context-shift --reasoning-format none --jinja "${spec[@]}"
