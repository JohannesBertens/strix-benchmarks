"""Project full log probabilities onto the common teacher partition."""

import torch
from score import VOCAB, K


def project(doc, pos, lp, fixture, teacher=None, *, vocab=VOCAB):
    if lp.shape != (vocab,):
        raise ValueError(f"expected {vocab} logits, received {lp.shape}")
    # Stable sort breaks ties by ascending token ID.
    ids = (
        lp.argsort(descending=True, stable=True)[:K]
        if teacher is None
        else torch.tensor(teacher["ids"], device=lp.device)
    )
    selected = lp[ids]
    # Avoid cancellation when the retained probability rounds to one.
    tail = lp.index_fill(0, ids, -torch.inf).logsumexp(0)
    target = doc["ids"][pos]
    return {
        "w": doc["w"],
        "position": pos,
        "target": target,
        "fixture": fixture,
        "ids": ids.tolist(),
        "lp": selected.tolist() + [tail.item()],
        "top1": lp.argmax().item(),
        "target_lp": lp[target].item(),
    }
