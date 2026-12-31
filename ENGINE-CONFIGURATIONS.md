# Qwen4 single-request configuration review

This review describes the December 17 matrix. To reproduce the December 31 dashboard entries, use the [release overrides](scripts/halogen/CHECKPOINTS.md) and [run manifest](results/reference/20261231T131314Z/runs.json).

Checked 17 December 2026 on one gfx1151 host. The version check used GitHub
releases and tags, GHCR image tags, PyPI for hrx-loom, and source revisions for
forks. Version numbers describe the engine or patchset. Some packages have
independent model and runtime revisions. A newer release alone is no evidence
of a speedup.

## Release changes

| Launcher | Previous → selected | Configuration reviewed |
|---|---|---|
| [Super Roc](scripts/superroc/README.md) | 0.26.0 → [0.26.2](https://github.com/kingjones30/superroc/releases/tag/v0.26.2) | Compare one-session Auto with the combined DFlash2 and MTP recipe against explicit AR and MTP. Keep the shared-expert overlay loaded. The separate tuned tier can change expert routing. |
| [Gufo](scripts/gufo) | 0.42.0 → [0.43.0](https://github.com/gufo-org/gufo/releases/tag/v0.43.0) | Test Q4, Q8 and UD-Q8 with AR, MTP and DFlash2. Use the same GGUF for native quality capture and serving. Disable RAM reuse. |
| [Crucible](scripts/crucible) | 0.44.33 → [0.45.1](https://github.com/jaedync/crucible-strix-halo/releases/tag/v0.45.1) | Preserve the host PLE setting and 4,096 prefill size. Compare seven speculative tokens with serial decode. The DFlash2 arm loads its own draft model. Use the default seven-token prompt lookup for MTP and disable lookup for DFlash2. The full draft head requires a separate serial run. |
| [libosmos](scripts/libosmos) | 0.30.3 → [0.31.2](https://github.com/mrsirg97-rgb/libosmos/releases/tag/v0.31.2) | Compare the inline drafter with AR. Keep slot retention disabled. The chat template contributes 40 input tokens. |
| [Strix-llama](scripts/strix-llama) | b13721 → [b13753](https://github.com/halo-box/strix-llama.cpp/tree/b13753) | Use one HIP session, Flash Attention and the build's own libllama for quality. Try the seven-token selector as well as native MTP. |

## Other engines and model packs

| Launcher | Selection | What to check |
|---|---|---|
| [FastAsFuck](scripts/fastasfuck) | 1.8.0 | [Default accelerators](https://github.com/Cheblan/fastasfuck/blob/7ced471/docs/CONFIGURATION.md#L138-L149) include suffix drafting and both two-stage heads. Verify greedy text, output count and KLD separately. A verified draft does not prove that the two-stage target head always selects the same token. |
| [Halogen](scripts/halogen) | 0.23.5 | Keep prompt lookup enabled with MTP. AR explicitly requests serial generation. Prompt caching stays off in both. |
| [PaoAI](scripts/paoai) | 2.3.0 | Use the shipped Q4 and Q8 profiles with the matching PLE. Only AR strips the speculation arguments. |
| [libstrix](scripts/libstrix) | 0.3.4 | Pair each FP8 pack and GPTQ-Int4 with model-dtype KV. Distinguish restored PLE weights from the original local repack. Keep prefix caching off and allocate enough context for all six prompts. |
| [llama.cpp](scripts/llama.cpp) | v1.2.0 | Test Q4, Q8 and UD-Q8 using 4,096-token microbatches. The [DFlash2 recipe](https://github.com/ggml-org/llama.cpp/blob/v1.2.0/docs/speculative.md#dflash2-draft-dflash2) uses a separate GPU drafter and at most seven tokens per round. |
| [Loom](scripts/loom) | hrx-loom 0.3.0 | Select each package's native preset. Compare CROWN, MASTERCLASS, Ciru Super and hybrid UD modes. Preserve the generated chat packs' compact settings where required. Gufo 0.42.0 remains the capture ABI. |
| [Ciru Super](https://github.com/DuragonYama/qwen4-ciru-super/tree/e294582c) | e294582c | Overlay the program on MASTERCLASS v6.1. Preserve its separate quality row because changing the program can affect the distribution. |
| [gfx1151](scripts/gfx1151) | 59b7165 + 4bf73a8a | [6994aa1b](https://github.com/lide4144/qwen4-gfx1151-engine/blob/6994aa1b/scripts/serve.sh) changed the launch and profiling scripts. The fork patches match. Use the long profile's 8,192 batch, 4,096 microbatch and explicit Q8 MTP sidecar with depth two. |
| [Hon6](scripts/hon6) | 7c144af9 | Test draft-MTP and the DFlash2 selector on the same HIP target. The separate hon6t format is a different pack. |
| [Patched Gufo](scripts/snailgufo) | c4724bfc + 379edb60 | Keep the patch's base revision. MTP loads successfully. DFlash2 rejects this Q4 target at startup because the patched engine requires Q8_0 embedding and output tensors with no custom head format. |
| [Strix-Qwen4](scripts/strix-qwen4) | 96959d64 | Use adaptive MTP depth for speculative decoding. Preserve the raw template and zero RAM cache. |
| [Brane](scripts/brane) | e0174b09 | Load the 1207 draft head for MTP and use G34Mix with its original PLE. The capture patch applies BENCH_IGNORE_EOS to AR and speculative branches during speed tests. The [first MTP capture](results/brane/20261219T093546.020706Z/speed/speed.jsonl) stopped at 79 tokens on a code prompt and is excluded. Treat absent cache counters as unknown. |
| [Abyss](scripts/abyss) | d573be60 | Compare the bundled draft path with serial decode using the same Q4 HQ model. Keep KLD windows inside the native chunk boundary. |
| [ugollm](scripts/ugollm) | 9d1ca383 | Dynamic 32-token chunks compiled but failed the prefill screen. Larger fixed chunks need a compiler memory fix before another full run. |
| [Engine Lab](scripts/strix-lab/README.md) | paused | Wait for tiled AR prompt processing or evaluate a separate MTP recipe if resumed. |

The shortlist uses the median of the six client-timed decode medians. A
configuration must finish all prompts in all three launches. Concurrency is
a separate workload. It neither contributes to this ranking nor follows
from the number of sessions an engine advertises.
