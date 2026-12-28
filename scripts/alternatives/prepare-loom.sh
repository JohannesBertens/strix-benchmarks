#!/usr/bin/env bash
# Build the one-row target-only package without loading the draft or vision towers.
set -euo pipefail
cd "$(dirname "$0")/../../.cache/next3/DeepSeek-V4.1-Flash-1214-Strix-Halo-loom"
export BUILD_DIR=$PWD/build-target VISION=0 ROWS=1 CONTEXT=196608 PREFILL=1024
case ${1:-speed} in
  speed) ;;
  waves) export BUILD_DIR=$BUILD_DIR-waves ROWS=4 CONTEXT=147456 ;;
  *) exit 2 ;;
esac
export MAX_TOKENS=4096 PREFIX_CACHE=0 AUTO_DOWNLOAD=0
# Keep the upstream data staging and prefix cache settings. Use kit/build.py's
# explicit --draft none (the recipe's DRAFT_DEPTH=0 falls back to a tuned depth).
# Match the literal variable reference in the upstream shell script.
# shellcheck disable=SC2016
sed -e 's/DS4_DSPARK=1/DS4_DSPARK=0/' \
    -e 's/--draft dflash --draft-depth "$DRAFT_DEPTH"/--draft none/' \
    scripts/prepare.sh >scripts/prepare-target.sh
bash scripts/prepare-target.sh
