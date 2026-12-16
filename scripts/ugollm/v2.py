"""Collect full ugollm causal predictions."""

from causal import run_reader


def dump(work, docs):
    run_reader("ugollm", work, docs)
