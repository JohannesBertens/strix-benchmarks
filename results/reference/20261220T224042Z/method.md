# December 20 release analysis

## What changed for Qwen4?

Four agents finished in 108.3 seconds on 0.34.3, down from 238.1 seconds on 0.34.2. The 54.5% wall-time reduction falls inside the range reported for other packs. Both versions produced the same 7,714 answer tokens by count with matching token hashes on all 32 turns, and each reached four simultaneous streams.

The shared KV pool grew from 65,536 tokens (0.82 GiB) to 262,144 tokens (3.27 GiB). The worker reused a prefix on every follow-up, up from 13 of 28. Median time to first token fell 93.1%, p95 fell 64.9% and p99 fell 53.7%. Median time to the last token also fell, from 24.47 to 8.98 seconds. This comparison measures all changes together. It cannot separate the effects of the larger pool, scheduling and kernels.

Independent requests had no reported cache hits and reached full overlap. At 16 clients, 0.34.3 completed 137.0 tokens/s end to end, down 3.6% from 142.2. Median first-token latency rose from 12.25 to 13.96 seconds. For long-running conversations, test 0.34.3 first. For unrelated prompts, compare under the expected arrival rate before replacing the prior build.

Halogen mixed reached 226.1 end-to-end tokens/s at eight clients and 243.3 at sixteen. The additional clients raised median time to first token from 3.65 to 7.17 seconds. Eight clients offer a better latency trade-off for interactive use on this workload. At C16 the two engines both generated 8,192 tokens, but the model formats and HTTP prompt handling differ. We did not run the libosmos native agent test on Halogen.

## Which changes apply here?

- [libosmos 0.34.1](https://github.com/mrsirg97-rgb/libosmos/releases/tag/v0.34.1) accelerates Muse-Glimmer’s long-context global attention and DFlash2 drafter. Its published gains at 340K and eight streams are model-specific.
- [0.34.2](https://github.com/mrsirg97-rgb/libosmos/releases/tag/v0.34.2) focuses on Mistral 5 NemoChonk-Nano. Its authors measured 7.7–11.5% more drafted throughput at eight streams, with prefill changes varying by weight format. It serves as our control for the next release.
- [0.34.3](https://github.com/mrsirg97-rgb/libosmos/releases/tag/v0.34.3) sizes the automatic KV pool across lanes, batches prefill and interleaves chunks of up to 2,048 tokens with active decodes. Keeping a conversation in memory can avoid processing a growing history again. This can improve follow-up latency even if single-request decode stays flat. The developers reported 42.4–59.1% lower wall time on four-agent tests of MiniCPM5, Inkling, Muse-Glimmer and NemoChonk-Nano INT4. Those figures exclude Qwen4. The Qwen4 INT4 routing optimization also falls outside this FP8 test.
- [Halogen 0.23.10](https://github.com/peonist-ai/halogen-flash-server/blob/v0.23.10/CHANGELOG.md) was the latest tag, image and main-branch release at the check. It includes the earlier fixes for concurrent sampled tool calls and short thinking replies, plus long-prompt improvements and a corrected draft acceptance counter. We used the optional mixed block drafter and HT4 v2 head.

## Reproduce the [measurements](report.md)

Use the [repository prerequisites](../../../README.md#quick-start) with the Qwen4 FP8 pack and Halogen HT4 model files. Reserve the idle GPU and check port 18088. From the repository root, build both libosmos tags. The build script checks their Git commits and initializes the pinned submodule.

```bash
VERSION=0.34.2 scripts/libosmos/build.sh
VERSION=0.34.3 scripts/libosmos/build.sh
```

For Halogen, use the [mixed drafter](https://huggingface.co/peonist-ai/halogen-qwen4-35b-a3b-ht4/blob/main/qwen4-35b-a3b-dflash2-mixed.hgn) with SHA256 `a5d6a3d54275f58c314b6232bac245b8fcc282ffb964c39fa81c9a8010ed8c2a`. The [release pins](../../../scripts/screen/releases.json) identify the container digest. The following commands assume the drafter is in the local screen cache.

```bash
for phase in speed waves; do
  MODE=mtp HALOGEN_DF2_FILE="$PWD/.cache/screen/qwen4-35b-a3b-dflash2-mixed.hgn" scripts/halogen/benchmark.sh "$phase"
done
```

Use the original pack for native agent trials. Use the [cold pack copy](../../../README.md#cold-libosmos-runs) for independent libosmos waves. This copy sets `slots.keep` to false and retains absolute model paths. The speed phase sets this itself.

```bash
for version in 0.34.2 0.34.3; do
  MODE=mtp VERSION="$version" scripts/libosmos/benchmark.sh agents
done
for version in 0.34.2 0.34.3; do
  MODE=mtp VERSION="$version" OSMOS_PACK="$PWD/.cache/latency/cold" scripts/libosmos/benchmark.sh waves
done
MODE=mtp VERSION=0.34.2 scripts/libosmos/benchmark.sh speed --short
MODE=mtp VERSION=0.34.3 scripts/libosmos/benchmark.sh speed
```

Both tags contain the same [agent benchmark](https://github.com/mrsirg97-rgb/libosmos/blob/v0.34.3/tools/serve/agent_bench.py). The wrapper supplies 16,384 prose and 8,192 code IDs from the repository’s fixed 32K fixtures. These replace upstream local files, so the workload is comparable between these builds but differs from the vendor prompts. Seed 1 determines the appended tokens, output limits and simulated tool waits. Each of four lanes has eight turns with its own generated answers carried into subsequent context, a 65,536-token limit, a shared 96 GiB budget, inline MTP and disk slots off. A conversation may still reuse resident KV. Any answer mismatch can change later inputs.

The native worker reports first and last token times. Peak overlap counts simultaneous first-to-last-token intervals. HTTP waves use first-to-last response text and a different set of independent prompts. The HTTP comparison uses 16 slots and includes queueing and prefill in end-to-end throughput. Halogen takes raw continuations while libosmos adds a chat template. Early stops are counted at actual length. Treat latency tails as observations from one run per concurrent workload.

Rebuild the tables and dashboard data with `.venv/bin/python scripts/common/latency_report.py results/reference/20261220T224042Z`. The [manifest](runs.json) identifies the successful captures.
