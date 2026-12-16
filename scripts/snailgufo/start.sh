#!/usr/bin/env bash
# shellcheck source=scripts/common/env.sh
source "$(dirname "$0")/../common/env.sh"
weights
draft
launch "${gpu[@]}" --userns=keep-id:uid=1000,gid=1000 -p 127.0.0.1:18088:8080 -v "$models:/models:ro" -v "$PWD/.cache/snailgufo:/app:ro" -v "$PWD/.cache/snailgufo/libopus.so.0:/usr/lib64/libopus.so.0:ro" --entrypoint /app/gufo "${GUFO_BUILD_IMAGE:-localhost/mbufo-build:1213}" serve --host 0.0.0.0 --port 8080 llm --model "/models/$file" --sessions "$slots" --context "$ctx" --served-model-name bench --cache-ram-bytes off "${spec[@]}"
