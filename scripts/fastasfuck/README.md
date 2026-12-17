# FastAsFuck 1.8.0 accelerator check

The server ships with all three accelerators enabled. The original launcher
overrode them on the command line. The packaged configuration also explicitly
enables both two-stage heads. The repository history records no rationale
for disabling them. The updated launcher lets the configuration and image
choose. It still disables prompt caching, vision and uncensoring for this
text comparison and sets MTP according to the benchmark mode.

## Matched trials on December 17

Each cell gives the median of six prompt medians in tokens/s. Each prompt
ran once after warm-up on each of three fresh launches. All 72 requests
returned 128 tokens with zero reported cache reuse and peak overlap one.
The launches used capacity 1,048,576, one slot and Q8 KV. The chat
template added 29 tokens to the nominal input length.

| Mode | Accelerators | Prefill | Decode | Decode gain |
|---|---|---:|---:|---:|
| AR | [Disabled](../../results/fastasfuck/20261217T204201.876000Z/speed/summary.json) | 3,164.4 | 57.55 | |
| AR | [Default](../../results/fastasfuck/20261217T201217.501237Z/speed/summary.json) | 3,205.0 | 63.39 | 10.1% |
| MTP | [Disabled](../../results/fastasfuck/20261217T203351.263520Z/speed/summary.json) | 3,164.5 | 78.32 | |
| MTP | [Default](../../results/fastasfuck/20261217T200401.389983Z/speed/summary.json) | 3,168.4 | 89.70 | 14.5% |

The defaults ran first. A low-priority CPU build overlapped part of the AR
default trial, and the controls ran with compilation paused. The percentages
are descriptive. Each configuration repeated its own output exactly. The AR
configurations agreed on all six texts, the MTP configurations on two.
The controls set all three flags to off in a copy of qwen.conf via
`FAF_CONFIG`. Run `MODE=mtp scripts/fastasfuck/benchmark.sh speed`
with the stock config to reproduce the default arm.

## Why the scores can stay the same

[Suffix drafting](https://github.com/Cheblan/fastasfuck/blob/7ced471/serve/engine.cpp#L1792-L1804)
requires an MTP-capable backend. It proposes tokens for target verification.
The two-stage draft head rescans its candidates at Q8 precision. Disabling
it here [selects the dense Q4 draft copy](https://github.com/Cheblan/fastasfuck/blob/7ced471/tools/fastasfuck_server.cpp#L271-L303).
Exact candidate scoring alone gives no guarantee that two different
candidate lists, verification batches or target projections produce
identical text on every prompt.

The [logprobs condition](https://github.com/Cheblan/fastasfuck/blob/7ced471/serve/engine.cpp#L1476-L1479)
disables candidate-only output. The [verify head](https://github.com/Cheblan/fastasfuck/blob/7ced471/runtime/qwen4moe.cpp#L3645-L3663)
then returns full-row logits internally. The HTTP API exposes at most 20
entries. The [greedy sampler](https://github.com/Cheblan/fastasfuck/blob/7ced471/serve/sampler.cpp#L258-L261)
can still take candidates with top_k zero, so the logprobs flag matters.

The [AR](../../results/fastasfuck/20261217T202716.207207Z/kld/scores.json)
and [MTP](../../results/fastasfuck/20261217T202029.887349Z/kld/scores.json)
reruns each reproduced all 1,180 returned distributions from the previous
[AR](../../results/fastasfuck/20261214T080037.679045Z/kld/raw.jsonl) and
[MTP](../../results/fastasfuck/20261214T080713.581702Z/kld/raw.jsonl)
captures. On the 1,179 usable teacher positions both scored 0.129472 nats
and 82.44% top-1 agreement, with zero request errors. Compare these v1
symmetric top-20 lower bounds only with the same protocol and cutoff.

## Calibration

The matched trials used the original read-only mount. For future launches
the server can write its PCA basis and hardware calibration to
`.cache/fastasfuck/faf-1207`. The four model inputs remain read-only.
The [cache loader](https://github.com/Cheblan/fastasfuck/blob/7ced471/runtime/act_pca.cpp#L276-L307)
checks a fingerprint. A file with the right name can still miss.
A separate startup check generated a 2,097,216-byte basis and the second
launch logged a cache hit. Prompt caching remains disabled.

## Short-prompt isolation

[Eight combinations](../../results/fastasfuck/20261217T205049.446728Z/heads)
each ran once under MTP with a fresh server and the same two short prompts.
Directory order is draft head, verify head, suffix drafting. The code
response was identical in all eight. On prose the four runs with the
two-stage draft head enabled produced one text and the four with it disabled
produced another. The first difference was at character offset 252.
Switching only the verify head or suffix drafting did not change either
short response. This localizes an observed difference to the draft setting
on one prompt. It does not isolate a kernel or establish which text is
better. Reproduce with the command in [check-heads.py](check-heads.py).
