#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$here/../../.cache/quality/instruction_following_eval"
cd "$here/../../.cache/quality"
test -x env/bin/python || uv venv --python 3.12 env
uv pip install --python env/bin/python pyarrow==27.0.0 math-verify==0.9.0 nltk==3.10.4 langdetect==1.0.9 absl-py==2.5.1 immutabledict==4.3.1
get() {
  test -s "$1" || { curl -fsSL --retry 3 "$2" -o "$1.part" && mv "$1.part" "$1"; }
}
hf=https://huggingface.co/datasets
get human.jsonl "$hf/evalplus/humanevalplus/resolve/d32357cf319e50e9c8d8dab5ea876c72b0fd321b/test.jsonl"
get math.jsonl "$hf/HuggingFaceH4/MATH-500/resolve/6e4ed1a2a79af7d8630a6b768ec859cb5af4d3be/test.jsonl"
get mmlu.parquet "$hf/TIGER-Lab/MMLU-Pro/resolve/b189ec765aa7ed75c8acfea42df31fdae71f97be/data/test-00000-of-00001.parquet"
get gpqa.zip https://raw.githubusercontent.com/idavidrein/gpqa/main/dataset.zip
for file in evaluation_lib.py instructions.py instructions_registry.py instructions_util.py data/input_data.jsonl; do
  get "instruction_following_eval/${file##*/}" "https://raw.githubusercontent.com/google-research/google-research/e6890f85757dd84e27ca6df2dd30651dafad28e0/instruction_following_eval/$file"
done
mkdir -p nltk_data/tokenizers
get nltk_data/tokenizers/punkt_tab.zip https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/tokenizers/punkt_tab.zip
sha256sum -c "$here/checksums"
env/bin/python -m zipfile -e nltk_data/tokenizers/punkt_tab.zip nltk_data/tokenizers
podman build -t localhost/strix-human:1 -f "$here/Containerfile" "$here"
test -x teb/bin/python || uv venv --python 3.12 teb
uv pip sync --python teb/bin/python "$here/tools-requirements.txt"
