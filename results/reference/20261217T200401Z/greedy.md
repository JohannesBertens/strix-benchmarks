# Greedy agreement with autoregressive decoding

Each profile uses three fresh launches with the same six speed prompts, greedy decoding and 128 output tokens. The prose/code pairs span 3,669–5,079, 31,269–43,441 and 126,126–175,533 input tokens. We compare launch 1 with launch 1 and so on. Shared targets reuse the same AR evidence.

The API records text. We re-tokenize it with the pinned tokenizer, require exact round trips and check the server token count. Positions are one-based. Once a pair diverges, subsequent tokens have different histories. This checks observed output equivalence only. It cannot certify every greedy continuation, explain the cause of divergence or verify internal draft choices.

Length columns count identical completions out of six. Stable counts prompts with identical text on all three launches, shown as AR / speculative out of six each. Acceptance pools reported draft counts. A dash means no first difference or no reported acceptance data. The [per-launch results](greedy.json) give the first difference for each pair.

| Profile | AR evidence | Short | Medium | Long | Equal positions / 2,304 | Earliest difference | Stable | Acceptance |
|---|---|---:|---:|---:|---:|---:|---|---:|
| [Crucible EXL3 DFlash2](../../crucible/20261217T220241.902116Z/speed/speed.jsonl) | [AR](../../crucible/20261218T173037.261450Z/speed/speed.jsonl) | 0 | 3 | 3 | 1599 | 39 | 6 / 6 | 68.8% |
| [Halogen HT4 MTP](../../halogen/20261217T221459.767357Z/speed/speed.jsonl) | [AR](../../halogen/20261216T232853.224701Z/speed/speed.jsonl) | 6 | 6 | 6 | 2304 | — | 6 / 6 | 66.0% |
| [Ciru Super DFlash2](../../loom/20261218T000728.165993Z/speed/speed.jsonl) | [AR](../../loom/20261217T044526.878730Z/speed/speed.jsonl) | 6 | 6 | 6 | 2304 | — | 6 / 6 | — |
| [Ciru MASTERCLASS DFlash2](../../loom/20261217T210800.724329Z/speed/speed.jsonl) | [AR](../../loom/20261218T173638.253170Z/speed/speed.jsonl) | 6 | 6 | 6 | 2304 | — | 6 / 6 | — |
| [Crucible EXL3 MTP](../../crucible/20261217T220839.617434Z/speed/speed.jsonl) | [AR](../../crucible/20261218T173037.261450Z/speed/speed.jsonl) | 0 | 3 | 6 | 1665 | 39 | 6 / 6 | 63.4% |
| [Ciru Super MTP](../../loom/20261218T001336.011214Z/speed/speed.jsonl) | [AR](../../loom/20261217T044526.878730Z/speed/speed.jsonl) | 6 | 6 | 6 | 2304 | — | 6 / 6 | — |
| [Ciru MASTERCLASS MTP](../../loom/20261217T211518.692842Z/speed/speed.jsonl) | [AR](../../loom/20261218T173638.253170Z/speed/speed.jsonl) | 6 | 6 | 6 | 2304 | — | 6 / 6 | — |
| [Loom UD-Q4_K_XL DFlash2](../../loom/20261217T232927.239017Z/speed/speed.jsonl) | [AR](../../loom/20261218T174353.191661Z/speed/speed.jsonl) | 6 | 6 | 6 | 2304 | — | 6 / 6 | — |
| [CiruHalo Fast102 MTP](../../loom/20261217T234050.614538Z/speed/speed.jsonl) | [AR](../../loom/20261218T174926.125655Z/speed/speed.jsonl) | 0 | 3 | 0 | 1092 | 5 | 6 / 6 | — |
| [Loom UD-Q4_K_XL Auto](../../loom/20261217T234817.596899Z/speed/speed.jsonl) | [AR](../../loom/20261218T174353.191661Z/speed/speed.jsonl) | 6 | 6 | 6 | 2304 | — | 6 / 6 | — |
