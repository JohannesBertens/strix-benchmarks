# Mistral 5 Flash 422B A24B speed

These profiles use the Ciru [MASTERCLASS](https://huggingface.co/ciruai/Mistral-5-Flash-422B-A24B-Ciru-MASTERCLASS/tree/081809e855bba5e539ce3500359c3c168c9f922e) and [CROWN](https://huggingface.co/ciruai/Mistral-5-Flash-422B-A24B-Ciru-CROWN/tree/c088aac60233e0d3760c7696c4a5a92414811cbb) packs on a single AMD Strix Halo. Both use the bundled Loom 0.3.0+ciru.6, the chat preset, MTP depth 3, elastic backing and the publisher's memory budgets of 121,000,000,000 and 122,800,000,000 bytes respectively. The full runs use one text-only row with a 196,608-token context, 1,024-token prefill chunks and 4,096 maximum output capacity. Each request still asks for 128 tokens. The run-local card omits the separate Pixtral vision weights and image programs. Both pack trees on disk remain intact during measurement. This suite measures speed only.

## Installation

Use Linux x86-64 on gfx1151 with 128 GB unified RAM, GPU device access, glibc 2.39+, curl, uv, fuser and the repository Python environment. Allow at least 125 GiB on a local disk. Run from the repository root. Read each model's license. The pinned releases include executable components.

```bash
scripts/flash/setup.sh
.venv/bin/python scripts/flash/run.py masterclass --plan
.venv/bin/python scripts/flash/run.py crown --plan
```

Files live in `$HOME/models/mistral-5-flash` by default. Set MODELS to change the parent directory. The downloader validates files against the pinned repository metadata and verifies the wheel SHA-256. Identical LFS files share inodes on one filesystem. Treat both trees as immutable. An interrupted download can resume from its .part file. Setup with `--metadata` skips the parameter tensors for a CPU-only inspection. The isolated runtime lives in .cache/loom-ciru6.

## Measure

Check the GPU, port 18088, swap and RAM headroom before reserving the device. Run one command at a time. Review both screens before attempting long prompts. The driver records the minimum available memory, peak GTT, VRAM and swap in run.json. The first MASTERCLASS run used a 1 GiB guard. The current driver interrupts its own session after three consecutive one-second samples below 512 MiB available memory. To reduce allocator waste, CROWN uses 64 MiB weight slabs and 8 MiB state slabs. MASTERCLASS uses the Loom defaults of 1 GiB and 64 MiB. Both use the same text prompts, MTP depth, context and prefill capacity. The initial multimodal screen and interrupted runs are excluded from the comparison.

```bash
.venv/bin/python scripts/flash/run.py masterclass --short
.venv/bin/python scripts/flash/run.py crown --short
.venv/bin/python scripts/flash/run.py masterclass
.venv/bin/python scripts/flash/run.py crown
```

Each screen runs only the two 4K fixtures once. Full runs use three fresh server launches per pack. Each launch has one unmeasured warm-up followed by the same six prose and code prompts in 4K, 32K and 128K order. The shared client removes the Qwen envelope before applying Mistral chat formatting. It requests low reasoning, greedy decoding and 128 generated tokens. Private model cards disable prefix and session reuse. Every measured response must report zero cached input tokens and complete all 128 output tokens.

Prefill divides the server-reported input count by seconds to the first nonempty streamed text. Decode divides the remaining 127 tokens by the time from first to last text. First-text time includes prompt processing. Fixture sizes are labels. Actual token counts depend on the tokenizer and template. Report the median and range of three samples per prompt, then the median of those six prompt medians.

Find each capture in `results/mistral-5-flash/<profile>/<UTC>/`. Preserve failed attempts. Inspect run.json and the local speed/run-N/server.log before retrying only the failed profile. Keep the generated package, server logs, health and model discovery files local. Rebuild a fresh dashboard export from two full run directories in this order.

```bash
.venv/bin/python scripts/flash/export.py MASTERCLASS_RUN CROWN_RUN OUTPUT.json
```
