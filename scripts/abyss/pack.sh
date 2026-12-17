#!/usr/bin/env bash
# Qwen4 needs Abyss's qwen4moe layout. qwen4exp selects a different architecture.
set -euo pipefail
cd "$(dirname "$0")/../.."
source scripts/common/rocprim.sh
src=$PWD/.cache/zs-abyss-engine-d573be60
test "$(git -C "$src" rev-parse HEAD)" = d573be601630e456d399baf1f4037fec192d478b
hf=${MODELS:-$HOME/models}/Qwen/Qwen4-35B-A3B-c93e56b8
mkdir -p "$src/hf"
for f in "$hf"/*.safetensors "$hf"/config.json "$hf"/model.safetensors.index.json "$PWD/data/tokenizer.json"; do
 ln -sfn "$(realpath "$f")" "$src/hf/"
done
cd "$src"
HIPCC=${HIPCC:-/usr/bin/hipcc} cargo build --locked --release --bin abyss_pack
exec target/release/abyss_pack pack-qwen4 --input "$src/hf" --output "$src/q4-hq.gguf" \
 --preset qwen4-q4-hq --threads "${JOBS:-6}" --no-isolate-ple --shard-gib 48 "$@"
