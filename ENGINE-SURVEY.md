# Strix Halo Qwen4 engine survey

Checked 16 December 2026 for Qwen4-35B-A3B on a single Ryzen AI Max+ 395
with an integrated Radeon 8060S (gfx1151). The figures below come from
the linked publishers. The different workloads prevent a direct ranking.
Rates are generated tokens/s unless labelled prefill. The speed suite here
times six cold requests on three fresh servers, with a warm-up on each.
An AR run cannot validate a headline that includes a drafter.

## Candidates with hardware-specific results

| Candidate | Published workload and rate | What needs controlling |
|---|---|---|
| [Strix Halo Engine Lab](https://github.com/hyukudan/strix-halo-engine-lab/blob/9aab39acfe72ba18ce153cebc9dc63f4340d03f0/README.md) | 154.2 code, 160.9 JSON and 72.6 prose. 32K prefill 2,539 FAST and 3,324 TURBO. | Single-node FAST Q4_K with MTP. [Paused](scripts/strix-lab/README.md) after measuring serial target-only prefill at 36–38 tokens/s. Exclude dual-node prefill and eight-client aggregate figures. |
| [Super Roc 0.26.0](https://github.com/kingjones30/superroc/blob/60db8b331918aee74a7327a706b6f3b00abed91f/README.md#qwen4-35b-a3b) | 114.3 at 1,576 prompt tokens and 141.3 at 26,831. Prefill 3,255 and 3,202. | ROCmFP4, shared-expert overlay, hybrid DFlash2 and MTP, temperature zero, 256 output tokens, cold. Keep the overlay in the AR test. |
| [Brane AMD](https://github.com/melon6142-eng/brane-amd/blob/e0174b09ffa7abab39ffd83d216179b8354f148c/README.md) | 111.01 English prose and 197.70 code edits. Including prefill reduces those to 108.40 and 165.43. | G3/G4 mix with MTP and adaptive speculation. Its 131,072-token example cannot hold our largest 175,533-token input. Verify PLE loading and count the full request. |
| [Hon6](https://github.com/hon6/hon6-qwen4-inference/blob/7c144af9767765196b01fd1f577ab24bc084ae08/README.md) | 106.2 prose, 180.0 code and 3,050 prefill at 128K. | Separate the dedicated hon6t draft path and custom dense4 pack from the fork's llama-server on the shared GGUF. |
| [Strix-Qwen4](https://github.com/Nowayz/strix-qwen4/blob/96959d641add3bb917a80cd82fc970519ebad282/README.md) | A 6,605-token HIP review reports 46.8 AR and 103.4 with drafting. Short structured JSON is much faster. | The built-in perplexity path makes it possible to measure the target model. Distinguish the optional HIGGS repack and each speculative mode. |
| [ugollm 2.2](https://github.com/uvar-apps/ugollm/blob/9d1ca3834cb306b4d6b872ba30c9a8ca345d0092/README.md) | 80.1 UD-Q4 and 55.2 UD-Q8. Prefill 2,135 and 1,900. | Medians on a state-reusing multi-turn replay with MTP. Only new prompt tokens count in its prefill rate. Separate tinygrad compilation from generation. |
| [Strix-llama.cpp](https://github.com/halo-box/Qwen4-35B-A3B-Strix-Halo-strix-llama) | ROCm 57.3 prose and 92.8 code, 2,097 prefill at 128K. Vulkan 55.5 and 95.6. | The original recipe used b13721. The new comparison uses b13753. One slot avoids the documented batched HIP issue. |
| [Qwen4 gfx1151 fork](https://github.com/lide4144/qwen4-gfx1151-engine/blob/4bf73a8ab3308958857085f9e465b45e565a9236/README.md) | 42–44 AR, 62 code and 54 prose with MTP, 2,388 prefill at 8K. | Applies 42 patches to b12973. The publisher uses Q4_K_M. Our standard Q4 is UD-Q4_K_XL. |
| [Ciru Super](https://github.com/DuragonYama/qwen4-ciru-super/blob/e294582cb428134714b497ebfea0fbcd566d237a/README.md) | 152.5 single-stream with DFlash2, 384.9 aggregate at eight streams. | Loom program variant for MASTERCLASS v6.1. Compare on matching weights. The 16 and 32 stream totals change the number of active rows. |
| [Snailbrainx Gufo](https://github.com/snailbrainx/qwen4-35b-strix-halo/blob/379edb601e90efe53b06502cf678119eec263982/README.md) | 84 prose and 140 code per second, 2,866 prefill at 128K. | Patched Gufo build. The 213 figure is list generation. The patch and its base revision need to stay paired. |

## Other relevant implementations

- [Abyss](https://github.com/uncrayon/zs-abyss-engine/tree/d573be601630e456d399baf1f4037fec192d478b/scripts/benchmark_qwen4) has a Qwen4-specific benchmark and native scoring code. The prominent 2,196 prefill and 41.1 decode numbers in its general README are for Inkling, so exclude them from Qwen4 comparisons.
- [Strata](https://github.com/Niko1221/Strata/blob/main/docs/QWEN4_35B.md) reports a 15–16% decode improvement on a Halo over its own 0.1.75.1 build. The exact path and optional lossy acceleration deserve separate rows. A relative improvement alone does not establish an absolute speed.
- [FastFlowLM](https://github.com/ROCm/FastFlowLM/releases) and [XDNA2](https://github.com/AyaSakura-comp/llama.cpp-xdna-npu) target the NPU. This Linux host exposes no accelerator device under /dev/accel. Do not mix NPU-only numbers with GPU performance.
- [Stock vLLM mixed precision](https://github.com/kvk-og/qwen4-bf16-fp8-vllm) reports roughly 25 in a single stream using a BF16 core with FP8 embeddings. [Another vLLM configuration](https://github.com/dashaun/amd-halo-vllm-rocm) reports 23.4 with one request. These are useful precision references, with a different memory footprint from libstrix.
- [Chameleon](https://www.reddit.com/r/StrixHalo/comments/1yloqb4/chameleon_on_strix_halo_35b_moe_at_173_toks/) changes the checkpoint to a Swift derivative. Its high acceptance rate cannot be attributed to an engine alone. [Halo-Halo](https://github.com/rossbrigoli/halo-halo) lists a performance target.
- [Chinook](https://github.com/danexpo/chinook), [Ember](https://github.com/Chromadera/ember), [ROCmFPX-Engine](https://github.com/charlie12345/ROCmFPX-Engine), [Glacier.Strix](https://github.com/ian-cowley/Glacier.Strix) and [Project Maya](https://github.com/mw00/project-maya) have related Qwen4 work. The headline results reviewed were on other hardware or lacked a comparable single-Halo measurement. Support for gfx1151 alone is insufficient evidence.

- [Lucebox](https://github.com/Luce-Org/lucebox) uses LuceQwen4 Fast on the R9700. The Ryzen can hold overflow slots. [Radiance](https://github.com/opengfx1030/radiance/blob/main/docs/QWEN4-35B.md) also quotes the R9700 for Qwen4. Neither rate measures single-Halo decoding.
- [The Windows Qwen4Exp port](https://github.com/jamesweiym-ops/win-Qwen4exp-rocm-Strix-Halo) targets a different OS. [An independent Strix-llama test](https://github.com/huppiflupp/strix-halo-llm-speeds) changes trunk quantization, so its figures belong with the fork's variants.

## Running the added profiles

Use the [shared environment](README.md) and run from the project root.
The following commands build only the named engines in `.cache`. All HIP
builds target gfx1151. Inspect upstream code before building. The server
and v2 probe must use the same build and weights.

```bash
for engine in hon6 strix-llama gfx1151; do
  scripts/llama.cpp/build-fork.sh "$engine"
done
for engine in brane strix-qwen4 abyss ugollm; do
  scripts/common/build-native.sh "$engine"
done
scripts/abyss/pack.sh
scripts/strix-lab/build.sh
scripts/strix-lab/build.sh convert
scripts/snailgufo/build.sh
scripts/superroc/build.sh
scripts/loom/install-super.sh
```

- Abyss expects its own `qwen4moe` GGUF. Its packer reads the pinned BF16
  checkpoint and repository tokenizer, producing one 30.59 GiB Q4 HQ file.
  It stores GDN and attention weights in a mix of formats and uses IQ4_NL
  for PLE. The shared Unsloth file declares `qwen4exp`, which this reader
  assigns to Flash-Next.
- Strix Halo Engine Lab uses its Q4_K converter on the pinned BF16 teacher
  in `$MODELS/Qwen/Qwen4-35B-A3B-c93e56b8`. Allow another 35 GB for its pack.
  The local build uses the Fedora ROCm compiler with newer LLVM
  for GDN and an unrelated linked Inkling2 source. The generated model SHA-256
  was `14b77600227cc86ef7dcff3a5c07d1171a0d7f74c8a729d770654b6798804595`.
  The native spool contains all token IDs, row indices and a terminal count.
  The importer verifies each against the original fixture before scoring.
- The llama.cpp variants, Strix-Qwen4, ugollm and patched Gufo
  default to the shared two-part Unsloth UD-Q4_K_XL. Use the existing
  [GGUF paths](scripts/common/env.sh). These tests isolate a common model
  path where possible. Hon6's standalone hon6t results require another
  weight format.
- Brane uses [G34Mix](https://huggingface.co/dubugomi/brane-amd-qwen4-35b-a3b-gfx1151/tree/27edcaa44e7b0f919c499839a5381337c8cfb828)
  and its tiktoken model in `$MODELS/dubugomi/brane-amd-qwen4-35b-a3b-gfx1151`.
  Its PLE source is the [original Qwen FP8 checkpoint](https://huggingface.co/Qwen/Qwen4-35B-A3B-FP8/tree/96ea0a85)
  in `$MODELS/Qwen/Qwen4-35B-A3B-FP8-96ea0a85-original`.
  Set `ROCM_PATH` for the HIP build if ROCm is outside `$HOME/rocm/rocm`.
- Super Roc uses the [ROCmFP4 pack](https://huggingface.co/kingjones777/Qwen4-35B-A3B-ROCmFP4-GGUF/tree/e296e5dd2d840110d16775e3e856a6000a531d77)
  in `$MODELS/kingjones777/Qwen4-35B-A3B-ROCmFP4-GGUF`.
  The [launcher](scripts/superroc/start.sh) specifies the main file,
  shared-expert overlay and optional MTP head. See [the 0.26.2 auto profile](scripts/superroc/README.md) for the combined DFlash2 and MTP recipe.
- Patched Gufo needs the same offline HIP build image as the regular
  [Gufo probe](scripts/gufo/build-v2.sh). The patch is paired with its
  original December 4 base. The local build omits the optional NPU runtime.
- Ciru Super needs the Loom prerequisites and
  `$MODELS/ciruai/Qwen4-35B-A3B-Ciru-MASTERCLASS-v61`.
  The overlay references its parameter directory. Keep both in place.

Run one phase at a time. For example, with `MODELS` defaulting to `$HOME/models`,

```bash
MODE=ar scripts/strix-llama/benchmark.sh kld
MODE=ar scripts/strix-llama/benchmark.sh speed
for phase in kld speed; do
  LOOM_MODEL="$PWD/.cache/ciru-super-e294582c" MODE=ar PRESET=vision-ar SMALL_PREFILL=1 \
    scripts/loom/benchmark.sh "$phase"
done
```

Use the [quality protocol](scripts/reference/README.md) to interpret
coverage. Speed measures one active request. A missing cache count
leaves cache use unknown. Only a separate waves test can establish
parallel throughput. Keep failed captures and retry just the affected
phase after diagnosing the cause.
