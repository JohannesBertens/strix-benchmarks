"""Collect full brane causal predictions."""

from causal import run_reader


def dump(work, docs):
    run_reader("brane", work, docs)
