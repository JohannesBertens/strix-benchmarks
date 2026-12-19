# Next wave · completed December 19

All 38 profiles have [speed and matching quality evidence](results/reference/20261218T135743Z/report.md). This includes 33 additional speed suites, five AR controls also used for greedy comparisons and six additional quality captures. The original first wave had 37 valid profiles and one failed startup. The [concurrency extension](results/reference/20261217T200401Z/quality-c8.md) covers five further configurations alongside the original ten.

Loom UD-Q6 used fixed backing after two elastic memory reservation failures. Brane MTP used the corrected fixed-length capture path. The table records the original selection with the successful Q6 override.

## How we selected the first wave

We ranked the [December audit](results/audit-20261213/REPORT.md) with its
[release corrections](results/audit-20261213/UPDATE.md) by median decode over
all six prompts. The [December 16–17 follow-up](results/reference/20261216T221436Z/report.md)
covered AR only. Its fastest AR result was below the prior top-ten cutoff.
Historical rates select candidates only.

| Previous top ten | Historical median tok/s |
|---|---:|
| Ciru MASTERCLASS DFlash2 | 128.45 |
| Ciru MASTERCLASS MTP-3 | 125.45 |
| Halogen HT4 MTP | 122.40 |
| Loom UD-Q4_K_XL DFlash2 | 120.45 |
| Crucible EXL3 DFlash2 | 109.20 |
| Loom UD-Q4_K_XL MTP | 104.85 |
| CiruHalo Fast102 MTP | 104.65 |
| Loom UD-Q4_K_XL Auto | 102.10 |
| Gufo UD-Q4_K_XL DFlash2 | 100.25 |
| Gufo UD-Q4_K_XL MTP | 100.25 |

The first wave also includes Super Roc Auto and MTP, Strix-Qwen4 MTP,
and both DFlash2 and MTP for Ciru Super, halo-box/strix-llama.cpp, Hon6 and
Snailbrainx Gufo. See the [candidate survey](ENGINE-SURVEY.md) for the published
workloads. FastAsFuck AR and MTP and Crucible MTP already had fresh measurements.

The extension targeting 07:00 CET adds Ciru CROWN, Gufo Q8_0 and Gufo UD-Q8_K_XL
in both DFlash2 and MTP. It also adds MTP on CiruHalo Ultra, libosmos FP8 and
three libstrix targets (GPTQ-Int4, local FP8 and restored FP8).

Patched Gufo rejected the DFlash2 target at startup. Its failed attempt stays
unranked. PaoAI Q4 MTP fills that slot and the remaining morning time covers
PaoAI Q8 MTP and gfx1151 MTP, for 37 planned ranked profiles.

## Supplemental single-request profiles

Each mode is one speed profile. The settings apply to the launcher under
`scripts/<engine>/`. For Loom, the model value identifies the local model
directory. See the [configuration review](ENGINE-CONFIGURATIONS.md) before resuming.
Verify build, target weights and KV settings before reusing a matching AR capture.
A new capture uses v2 except for Super Roc, which uses v1 top-5.

| Engine | Target | Speed modes | Additional settings | AR KLD |
|---|---|---|---|---|
| superroc | Super Roc ROCmFP4 | AR | — | New |
| halogen | Halogen HT4 | AR | — | Match |
| crucible | Crucible EXL3 | AR | — | Match |
| libosmos | libosmos FP8 | AR | — | Match |
| gufo | Gufo UD-Q4_K_XL | AR | `QUANT=q4` | Match |
| gufo | Gufo Q8_0 | AR | `QUANT=q8` | Match |
| gufo | Gufo UD-Q8_K_XL | AR | `QUANT=ud8` | Match |
| loom | Ciru MASTERCLASS | AR | `LOOM_MODEL=.cache/audit/models/master SMALL_PREFILL=0` | Match |
| loom | Ciru CROWN | AR | `LOOM_MODEL=.cache/audit/models/crown SMALL_PREFILL=1` | Match |
| loom | Ciru Super | AR | `LOOM_MODEL=.cache/ciru-super-e294582c` | Match |
| loom | Loom UD-Q4_K_XL | AR | `LOOM_MODEL=.cache/audit/models/udnew PRESET=vision-mtp` | Match |
| loom | Loom Q4_K_M | MTP | `LOOM_MODEL=.cache/audit/models/q4km COMPACT=1 PRESET=chat` | New |
| loom | Loom UD-Q6_K_XL | MTP | `LOOM_MODEL=.cache/audit/models/q6 FIXED=1 COMPACT=0 PRESET=chat` | New |
| loom | Loom UD-Q8_K_XL | MTP | `LOOM_MODEL=.cache/audit/models/q8 COMPACT=0 PRESET=chat` | New |
| paoai | PaoAI Q4 | AR | `QUANT=q4` | Match |
| paoai | PaoAI Q8 | AR | `QUANT=q8` | Match |
| libstrix | vLLM + libstrix GPTQ-Int4 | AR | `KV=auto QUANT=int4` | Match |
| libstrix | vLLM + libstrix FP8 restored | AR | `KV=auto QUANT=fp8-ple-control` | Match |
| libstrix | vLLM + libstrix FP8 local | AR | `KV=auto QUANT=fp8` | Match |
| snailgufo | Patched Gufo Q4 | AR | — | Match |
| strix-qwen4 | Strix-Qwen4 Q4 | AR | — | Match |
| brane | Brane G34Mix | AR, MTP | — | Match |
| abyss | Abyss Q4 HQ | AR, MTP | — | Match |
| hon6 | Hon6 Q4 | AR | — | Match |
| gfx1151 | gfx1151 fork Q4 | AR, DFlash2 | — | Match |
| strix-llama | halo-box/strix-llama.cpp Q4 | AR | — | Match |
| llama.cpp | llama.cpp UD-Q4_K_XL | AR, MTP, DFlash2 | `QUANT=q4` | Match |
| llama.cpp | llama.cpp Q8_0 | AR, MTP, DFlash2 | `QUANT=q8` | New |
| llama.cpp | llama.cpp UD-Q8_K_XL | AR, MTP, DFlash2 | `QUANT=ud8` | New |

Preserve failed captures and retry only failed phases. Engine Lab remains
paused, MBufo is archived and ugollm remains outside the matrix after its
prefill and memory checks.
