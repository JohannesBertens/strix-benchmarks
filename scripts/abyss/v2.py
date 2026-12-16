"""Collect full abyss causal predictions."""

from causal import run_reader


def dump(work, docs):
    run_reader("abyss", work, docs)
