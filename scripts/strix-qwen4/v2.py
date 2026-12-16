"""Collect full strix-qwen4 causal predictions."""

from causal import run_reader


def dump(work, docs):
    run_reader("strix-qwen4", work, docs)
