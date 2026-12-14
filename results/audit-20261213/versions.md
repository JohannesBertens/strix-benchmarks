# Version and model provenance

The release check started at 22:21 CET on 13 December 2026. The initial suite used that snapshot. The table compares the latest saved baseline for each engine with the tested build. Speed and quality baselines were collected separately between 5 and 13 December. No superseded engine binaries were rerun.

| Engine | Earlier build | Tested build | Source |
|---|---|---|---|
| Crucible | 0.44.12 | **0.44.19** | [Release](https://github.com/jaedync/crucible-strix-halo/releases/tag/v0.44.19) and release checksums |
| libosmos | 0.28.1 | **0.29.0** | [Source](https://github.com/mrsirg97-rgb/libosmos/tree/v0.29.0) at `c4e5d6d` |
| PaoAI | 2.1.0 | **2.2.0** | [Image](https://github.com/guevae2/paoai-engine/pkgs/container/paoai-engine), STRIX 1.0 GGUF |
| Gufo | 0.42.0 | 0.42.0 | [Release](https://github.com/gufo-org/gufo/releases/tag/v0.42.0) |
| Halogen | 0.23.4 | 0.23.4 | [Tag](https://github.com/peonist-ai/halogen-flash-server/tree/v0.23.4) and container |
| libstrix | 0.3.3 | 0.3.3 | [Release](https://github.com/asf0/libstrix/releases/tag/v0.3.3) |
| FastAsFuck | 1.8.0 | 1.8.0 | [Release](https://github.com/Cheblan/fastasfuck/releases/tag/1.8.0) |
| llama.cpp | 1.1.1 | 1.1.1 | [Tag](https://github.com/ggml-org/llama.cpp/tree/v1.1.1) at `1579b0254`. The binary prints a dev suffix at that exact commit. |
| Loom | 0.3.0 | 0.3.0 | [hrx-loom](https://pypi.org/project/hrx-loom/0.3.0/). The separate Gufo logit capture library moved from 0.41.0 to 0.42.0. |
| MBufo, archived | 0.48.0 | 0.48.0 | [Version tag](https://github.com/dardeaw/MBufo/tree/v0.48.0) at `f7d8404`. The repository’s latest-release pointer lagged its version tags. |

[Build verification](verified.txt) records installed image digests alongside registry digests. The libstrix registry index lists the installed Linux AMD64 manifest as a child. The two hashes refer to the same image. PaoAI publishes numbered tags without a latest alias.

[Loom package revisions](loom-revisions.txt) records the model sources used alongside the installed v6.0 comparison package. In the tables, `master` means Ciru MASTERCLASS v6.1 and `v60` means the already installed v6.0. `crown` is the distinct CROWN package. `udnew` is UD-Q4_K_XL. `fast` and `ultra` are CiruHalo Fast102 and Ultra. The generated packages use `q4km`, `q6` and `q8`. Their performance runs use the chat preset with drafting, while their supported native logit captures use the undrafted target.

Gufo and llama.cpp use Q4_K_XL and Q8_0. Gufo also tests UD-Q8_K_XL. MBufo’s Q8 and K8V4 labels describe KV cache precision on Q4 weights. Halogen uses HT4. libstrix runs resident PLE with 0.70 GPU utilization, FP8 KV, 8,192 context, MTP depth two in MTP mode, and W4 rescore on GPTQ-Int4. This run used the GPU path.

## Releases during the measurement window

The 14 December 16:01 CET recheck found three changes after the initial version freeze. [Crucible 0.44.25](https://github.com/jaedync/crucible-strix-halo/releases/tag/v0.44.25), [libstrix 0.3.4](https://github.com/asf0/libstrix/releases/tag/v0.3.4) and [libosmos 0.29.3](https://github.com/mrsirg97-rgb/libosmos/releases/tag/v0.29.3) were published during the run. The data in this report apply to the pinned builds in the table.

All three were then measured in the [release follow-up](UPDATE.md). See the [updated build evidence](update-verified.txt).

A second [Halogen tag check](https://github.com/peonist-ai/halogen-flash-server/tags) on 14 December still showed 0.23.4. The [publisher’s Qwen4 model list](https://huggingface.co/peonist-ai/models?search=qwen4) contained only [HT4](https://huggingface.co/peonist-ai/halogen-qwen4-35b-a3b-ht4). No official Q8-equivalent weights were found for this model.
