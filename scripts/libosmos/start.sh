#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
src=${OSMOS_SRC:-$PWD/.cache/libosmos-0312}
pack=${OSMOS_PACK:-$models/osmos/qwen4-35b-a3b-fp8}
if [[ $phase != waves ]];then slots=8;fi
out=${OUT:-$PWD/results/libosmos/manual-$$}
if [[ ${PLAN:-0} != 1 ]];then
  mkdir -p "$out"
  python3 - "$pack/osmos.json" "$out/config.json" "$slots" "$mode" "$phase" <<'PY'
import json,sys
src,dst,slots,mode,phase=sys.argv[1:]
with open(src) as f: cfg=json.load(f)
cfg.update(max_context=1048576,max_tokens=4096,parallel=int(slots))
if phase=="speed": cfg.setdefault("slots",{})["keep"]=False
if mode=="ar": cfg.pop("drafter",None)
else: cfg["drafter"]="inline"
with open(dst,"w") as f: json.dump(cfg,f,indent=2)
PY
  cd "$src"
fi
launch "$src/bin/osmos-api" --config "$out/config.json" --port 18088 --host 127.0.0.1 --engine "$src/bin/osmos-serve"
