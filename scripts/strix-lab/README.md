# Engine Lab is paused for Qwen4-35B-A3B

Exclude this build from scheduled runs and comparison tables. The single-node
HTTP path we used for autoregressive (AR) decoding reads the prompt one token
at a time. This makes cold requests impractical at long context.

## Where the time went

The [interrupted run](../../results/strix-lab/20261217T045616.244315Z/speed/speed.jsonl)
completed four of 18 requests on one launch, with peak overlap one, zero
reported cache hits and 128 output tokens each. Rates are tokens per second.
The comparison uses the 14 completed profiles in the [December report](../../results/reference/20261216T221436Z/report.md)
before ugollm, taking the median of their three-launch medians per case.

| Prompt | Seconds to first token | AR prefill | Peer prefill | AR decode | Peer decode |
|---|---:|---:|---:|---:|---:|
| Prose 3,669 | 96.04 | 38.20 | 2,429.60 | 36.83 | 48.85 |
| Code 5,079 | 132.49 | 38.34 | 2,642.25 | 37.70 | 48.65 |
| Prose 31,269 | 852.35 | 36.69 | 2,730.45 | 35.12 | 48.20 |
| Code 43,441 | 1,204.67 | 36.06 | 2,691.20 | 34.13 | 47.80 |

Time to first token consumed 99.69% of the 1,208.40 seconds for the last
request. Even the slowest peer reached 748.4 input tokens/s there, 20.8×
faster. These single observations diagnose the delay. Neither 128K case
completed. The log also warned that registered pages could be reclaimed
under memory pressure. Its impact was unmeasured.

## Why this happened

1. Our [AR launcher](start.sh) disables multi-token prediction (MTP) and
   selects the model's native eight experts with no rescaling. The
   [HTTP validator](https://github.com/hyukudan/strix-halo-engine-lab/blob/9aab39acfe72ba18ce153cebc9dc63f4340d03f0/apps/hip_decode_options.hpp#L2189-L2191) requires
   tiled MTP for ordinary single-node serving. Simply dropping the numeric
   expert option [failed at startup](../../results/strix-lab/20261217T034603.577804Z/run.json).
2. Explicit target-only serving with numeric expert count selects
   [serial MoE HTTP](https://github.com/hyukudan/strix-halo-engine-lab/blob/9aab39acfe72ba18ce153cebc9dc63f4340d03f0/apps/hip_decode_options.hpp#L1743-L1747).
   It [requires batch zero](https://github.com/hyukudan/strix-halo-engine-lab/blob/9aab39acfe72ba18ce153cebc9dc63f4340d03f0/apps/hip_decode_options.hpp#L2046-L2053).
   Switching profiles or increasing HTTP concurrency cannot enable tiled
   prefill on this path.
3. [Request dispatch](https://github.com/hyukudan/strix-halo-engine-lab/blob/9aab39acfe72ba18ce153cebc9dc63f4340d03f0/apps/hip_decode_token_main.cpp#L6445-L6464)
   returns through the serial handler. Its [adapter and loop](https://github.com/hyukudan/strix-halo-engine-lab/blob/9aab39acfe72ba18ce153cebc9dc63f4340d03f0/include/strix/serve/serial_target.hpp#L16-L65)
   omit multi-row execution and call the cursor with its
   [one-row default](https://github.com/hyukudan/strix-halo-engine-lab/blob/9aab39acfe72ba18ce153cebc9dc63f4340d03f0/include/strix/serial_request.hpp#L179-L188).
   The local server logged `ple-rolling: inactive; untiled-prompt`.
   I checked the same dispatch and loop at upstream `aeed68ca` and found
   no change.

The [publisher's 32K results](https://github.com/hyukudan/strix-halo-engine-lab/blob/9aab39acfe72ba18ce153cebc9dc63f4340d03f0/README.md#L193) are 2,539 tokens/s
on FAST and 3,324 on TURBO. Its FAST generation figures use native MTP.
That configuration requires the [pinned 1207 draft file](https://github.com/hyukudan/strix-halo-engine-lab/blob/9aab39acfe72ba18ce153cebc9dc63f4340d03f0/docs/models/qwen4-35b-a3b.md#L52-L65).
It remains untested here. Keep any future MTP result in a separate category.

The [v2 KLD capture](../../results/strix-lab/20261217T034040.148558Z/kld/scores.json)
covered 10,240 positions across 20 windows via the separate
[teacher-forced scoring path](https://github.com/hyukudan/strix-halo-engine-lab/blob/9aab39acfe72ba18ce153cebc9dc63f4340d03f0/docs/engine/prefill/teacher-forced-tiled-prefill.md).
Serial HTTP timing does not explain the high divergence.

## When to reconsider

Look for single-node tiled prompt processing with speculation disabled.
First check the server log and time one cold 4K request, then one 32K request.
Require both prefill and decode to reach at least one tenth of the matched
peer median on each before committing to the full suite. For the prose
fixtures above that is about 243 and 273 input tokens/s respectively,
and about 5 output tokens/s on both.
