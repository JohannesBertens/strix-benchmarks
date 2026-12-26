#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
d=.cache/warpgrid/src
if [[ ! -d $d ]]; then
    git clone --depth 1 --branch v0.12.0 --single-branch https://github.com/cglab-public/warpgrid.git "$d"
fi
test "$(git -C "$d" rev-parse HEAD)" = 1b43920ff3859fbae6c32d49370a30f593f87ca1
git -C "$d" diff --exit-code HEAD
# Fedora HIP 7.1 rejects alignas after __shared__ in two Nano declarations.
# Keep the original attribute and restore the clean pinned tree after compiling.
nano=$d/src/models/nemochonk/rocm/dsa_kernels.hip
cache=$d/src/prefix_cache.hpp
cache_backup=$(mktemp)
cp "$cache" "$cache_backup"
backup=$(mktemp)
cp "$nano" "$backup"
trap 'cp "$cache_backup" "$cache" && rm "$cache_backup"; cp "$backup" "$nano" && rm "$backup"' EXIT
sed -i 's/__shared__ alignas(16)/alignas(16) __shared__/g' "$nano"
# Hy4.1 uses slot-local prefix matching even with --no-prefix-cache.
# Force the existing cold prefill path for speed runs only.
sed -i '/if (max_truncate <= 0) return match_inplace_slot_prefix(slot_toks, prompt_ids);/i\    if (std::getenv("STRIX_COLD_PREFILL")) return 0;' "$cache"
grep -q STRIX_COLD_PREFILL "$cache"
make -C "$d" ROCM=1 ROCM_ARCH=gfx1151 -j"${JOBS:-3}" warpgrid
