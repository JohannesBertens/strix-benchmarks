#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
python3 scripts/flash/download.py "$@"
env=.cache/loom-ciru6
if [[ ! -x $env/bin/python ]]; then uv venv --python 3.12 "$env"; fi
uv pip install --python "$env/bin/python" 'hrx-loom[hf]==0.3.0' huggingface_hub
uv pip install --python "$env/bin/python" --reinstall --no-deps "${MODELS:-$HOME/models}"/mistral-5-flash/masterclass/engine/hrx_loom-0.3.0+ciru.6-*.whl
"$env/bin/loom-serve" --version
