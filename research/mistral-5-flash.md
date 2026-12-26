# Mistral 5 Flash 422B A24B on Strix Halo

The December 25 feasibility review below predates installation. On December 26 both releases were downloaded and verified. See the [speed protocol](../scripts/flash/README.md) for the text-only settings used on this machine.

| Pack | Pinned release | Repository size | Publisher’s memory budget | Served ID |
|---|---|---:|---:|---|
| MASTERCLASS | [081809e](https://huggingface.co/ciruai/Mistral-5-Flash-422B-A24B-Ciru-MASTERCLASS/tree/081809e855bba5e539ce3500359c3c168c9f922e) | 103.44 GiB | 121,000,000,000 bytes | mistral-5-flash-422b-masterclass |
| CROWN | [c088aac](https://huggingface.co/ciruai/Mistral-5-Flash-422B-A24B-Ciru-CROWN/tree/c088aac60233e0d3760c7696c4a5a92414811cbb) | 107.79 GiB | 122,800,000,000 bytes | mistral-5-flash-422b-crown |

Both [MASTERCLASS](https://huggingface.co/ciruai/Mistral-5-Flash-422B-A24B-Ciru-MASTERCLASS) and [CROWN](https://huggingface.co/ciruai/Mistral-5-Flash-422B-A24B-Ciru-CROWN) target Linux x86-64 on 128 GB gfx1151. The machine has the intended GPU and glibc 2.43. Both releases bundle the manylinux 2.39 wheel for hrx-loom 0.3.0+ciru.6. Use an isolated environment for the pinned wheel. The earlier Nano profiles used a different release.

**Storage is the immediate blocker.** The model volume showed about 11 GiB free. Summing the Hugging Face file metadata gives 111,069,435,818 and 115,743,049,963 bytes respectively. Deduplicating matching file hashes across the two pinned trees gives 122,632,879,431 bytes (114.21 GiB) before cache and download overhead. Use a larger volume or free space first. Verify every shared asset hash before linking. Keep both model cards and dense variants separate.

Memory is tight even after resolving storage. Linux reported 117 GiB total and 109 GiB available after the benchmark stopped. GTT capacity was 126,215,180,288 bytes. The recommended elastic pool sizes are ceilings, so fitting below the GTT limit does not establish that the models and KV cache will fit alongside the OS. Use one server at a time and monitor memory residency, swap and GPU activity before attempting long prompts.

## Speed benchmark changes

1. Add separate Flash profiles and a run directory outside the Nano comparison. Pin the revisions and engine hash and validate the served IDs and tokenizer. Never reuse Nano's divergence reference.
2. Start the bundled loom-serve with the release model.json and chat preset, the AMD device string from the model card, an elastic pool and the corresponding budget above. Use the benchmark's idle loopback port 18088. Both pinned presets specify four rows, draft depth 3, 4,096 prefill capacity and 1,048,576 positions. A declared capacity is not proof of available KV memory.
3. Disable prefix and session reuse on a run-local card. Validate the template, reasoning effort, actual input sizes and cold-cache counters. Start with a short single-request screen and check for swapping. Advance to six matched prose and code fixtures at 4K, 32K and 128K, with 128 generated tokens and three launches per pack. Record actual client overlap separately for any multi-client measurements.
