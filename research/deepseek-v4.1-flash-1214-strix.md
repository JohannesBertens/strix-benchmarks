# DeepSeek V4.1 Flash on one 128 GB Strix Halo

Research snapshot, 27 December 2026. **Try the 1.55 bpw HTR pack first.**
The official release I could verify was [DeepSeek-V4.1-Flash-1214](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214).
I found no corresponding 1215 checkpoint in DeepSeek’s Hugging Face catalog.
The numbers below are published claims and local storage calculations. We have
not run this model here.

## What fits

The important distinction is which tensors stay in memory. HTR compresses
the routed experts, keeps all 384 experts per layer available in unified
memory and retrieves Engram rows from NVMe. Its advertised bit rate describes
the routed weights. Applying that rate to the entire checkpoint would give
the wrong memory budget. The runtime is specific to these packed weights.

| Candidate | Memory and disk | Evidence and limitations |
|---|---|---|
| [HTR 1.55](https://huggingface.co/hstolte/DeepSeek-V4.1-Flash-1214-HTR-1.55BPW) | 108.55 GiB resident weights including draft, 211.55 GiB serving files | [Maintainer measurements](https://github.com/HawgAuto/HTR-Loom-Serve-DeepSeek/blob/main/docs/BENCHMARKS.md) show 43.8 tok/s across eight greedy prompts and 53.1 on Python. Best rounds, warm server, approximate prefill. |
| [HTR 1.65](https://huggingface.co/hstolte/DeepSeek-V4.1-Flash-1214-HTR-1.65BPW) | 114.45 GiB weights, 217.45 GiB serving files | [Independent 395 run](https://github.com/tomasreminek/strix-halo/blob/main/docs/htr-1214-165-20261224.md) showed 29.4 and 34.8 tok/s including prefill, with one 1M slot, two 400-token outputs, DSpark and Engram. Only about 1 GB free. The older build needed compatibility patches. A configured slot does not prove a 1M prompt was processed. |
| [Strix K2+K1](https://huggingface.co/hyukudan/DeepSeek-V4.1-Flash-1214-strix-k2k1-74g) | 74 GiB expert tier at 1.17 bpw, base and draft extra | The author reports 46.77 tok/s on one code workload. The card warns of repetition in long reasoning and code from the original allocation. Avoid this revision. The associated Engine Lab remains paused here. |
| [Gufo 0.45](https://gufo.blog/docs/0.45.0/models/deepseek-v4.1-flash) | UD-IQ2_XXS, 300.5 GB including tables | Alternative for greater weight precision. It streams routed experts from NVMe, adding SSD dependence. Gufo also documents UD-Q2_K_XL. These are different operating points from resident HTR. |

## Checks on mini-ai

- Ryzen AI Max+ 395, Radeon 8060S, gfx1151. Fedora 44, Linux 7.3.9, glibc 2.43, io_uring enabled. The [runtime prerequisites](https://github.com/HawgAuto/HTR-Loom-Serve-DeepSeek) match the CPU and GPU family. The kernel command line already includes `amdgpu.gttsize=126976` and `ttm.pages_limit=32505856`.
- Linux reports about 117.5 GiB system memory and the GPU reports 8 GiB reserved VRAM. These share one physical pool. Driver limits, allocations, desktop load and caches matter. The larger pack is marginal. Measure available memory, GTT, VRAM and swap under load before increasing context.
- The local SSD had 621 GiB free before any DeepSeek downloads. One HTR 1.55 install would leave about 409 GiB. To preserve 500 GiB free, first offload at least 91 GiB plus working space. The already archived Halogen and MASTERCLASS packs are candidates only after their active jobs finish and backup hashes are verified again. Serving Engram over SMB would introduce a different I/O workload.

### File accounting

Summing the Hugging Face manifests excluding `hessians_dense/` and `assets/`
gives the serving sizes above. The two LM4 files have matching LFS SHA-256
identifiers in both repositories and total 103.0 GiB. Counting all identical
file contents once across both revisions gives about 252.63 GiB. Use a
content-addressed local store or hard links for verified identical immutable
files. Ordinary independent downloads can occupy 429 GiB together.

- [1.55 revision ff555c9](https://huggingface.co/hstolte/DeepSeek-V4.1-Flash-1214-HTR-1.55BPW/tree/ff555c9b8d3b523340a3944e177021de6d183d67)
- [1.65 revision d47abd9](https://huggingface.co/hstolte/DeepSeek-V4.1-Flash-1214-HTR-1.65BPW/tree/d47abd9fb936c3ff77ea662eb2497f391803d076)

## Proposed speed screen

Use the [v0.0.6 Linux gfx1151 release](https://github.com/HawgAuto/HTR-Loom-Serve-DeepSeek/releases/tag/v0.0.6) and verify its published checksum. Its bundled kernels avoid the older local build patches. The following is an untested first launch from the extracted release directory. Wait for the active benchmarks to finish, check port 18088 and GPU availability, and keep the model on the local SSD.

```bash
model="$HOME/models/deepseek-1214/htr-155"
hf download hstolte/DeepSeek-V4.1-Flash-1214-HTR-1.55BPW \
  --revision ff555c9b8d3b523340a3944e177021de6d183d67 \
  --exclude 'hessians_dense/*' 'assets/*' --local-dir "$model"
test -s build/engram_meta.bin && test -s "$model/engram_ssd/engram_L01.lm4" &&
test -s "$model/engram_ssd/engram_L14.lm4" &&
DSV41_CED_TAIL=0 build/dsv41-loom-serve --model "$model" \
  --host 127.0.0.1 --port 18088 --max-seqs 1 --max-seq-len 32768 \
  --max-prefill-t 2048 --engram-cache-mib 1024 --prefix-cache-mib 0 --no-kv-cache
```

Check startup logs for Engram and DSpark. [Runtime settings](https://github.com/HawgAuto/HTR-Loom-Serve-DeepSeek/blob/main/docs/CONFIGURATION.md) allow exact prefill with `DSV41_CED_TAIL=0`. The default processes just the final 256 prompt tokens through the upper layers. Label default-mode measurements separately. Begin with the short prose and code fixtures, one warm-up, no cached prompt tokens and 128 generated tokens. Check memory and swap before increasing to 196,608 context for the long fixtures. Use actual tokenizer counts to confirm that every prompt fits. Compare the larger pack only after confirming memory headroom. Keep KLD separate.
