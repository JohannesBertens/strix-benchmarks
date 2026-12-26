# Qwen3.8-Flash-Next on Strix Halo

Research and execution plan · 26 December 2026 · Single Ryzen AI Max+ 395 with Radeon 8060S (gfx1151), Linux x86-64, 128 GB unified RAM. All performance figures below come from external tests. The [local speed harness](../scripts/flash-next/README.md) records independent measurements.

## Decision

Test **Crucible EXL3 4.05 with MTP-7**, **Halogen HT43 with the R2 HT4 drafter** and **Gufo UD-Q4_K_XL with DFlash2**, in that order. This gives us a strong single-stream candidate, a specialized low-memory alternative and a reusable GGUF that can also run under llama.cpp. They use different quantizations and execution paths. The comparison measures complete configurations. It cannot isolate engine speed or establish quality parity.

The [official checkpoint](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/tree/812d96e10a0dd82b69d749e68693698cf6c36daa) has a 125B backbone with 6B active per token, a separate 51B n-gram embedding and 4B MTP component. That explains why “125B” alone understates storage. Native context is 262,144 tokens. Use the open Flash-Next model, stock routing, text only and native context. No YaRN, Prime, vision, agent loop or KLD in this pass.

## What people download

[Hugging Face model search](https://huggingface.co/api/models?search=Qwen3.8-Flash-Next&sort=downloads&direction=-1&limit=200), queried 26 December, sorted by the API downloads field. These are repository counters across all platforms and files. [Hub counting rules](https://huggingface.co/docs/hub/models-download-stats) count individual GGUF downloads, including multiple files in a checkout. They cannot establish installed users, the most popular individual quantization or Strix market share. Engine-specific pack installers can also be underrepresented.

| Repository | Downloads | Implication for this host |
|---|---:|---|
| [Unsloth GGUF](https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF) | 9,663,173 | Most downloaded matching pack and explicitly supported by Gufo. |
| [ISTA-DASLab GSQ-RCO](https://huggingface.co/ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-GGUF) | 7,929,755 | Strong second choice for a llama.cpp quantization comparison. Confirm GPU kernels and MTP compatibility first. |
| [jesdga Basalt](https://huggingface.co/jesdga/Qwen3.8-Flash-Next-Basalt) | 7,893,062 | Targets NVIDIA hardware. No verified gfx1151 route for this pack. |
| [Agention Gyro](https://huggingface.co/agentionai/Qwen3.8-Flash-Next-Gyro-GGUF) | 3,453,946 | Interesting alternate quantization, lower priority without a comparable cold AMD test. |
| [ukisai Swift 1.5](https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF) | 3,161,000 | Derivative model, keep separate from stock weights. |

## Hardware evidence and pinned candidates

| Order | Target, including text-side draft assets | Local disk | Published evidence in tokens/s |
|---|---|---:|---|
| 1 | [Crucible 0.58.2](https://github.com/jaedync/crucible-strix-halo/tree/v0.58.2) · [turboderp EXL3 4.05bpw_h6_ng6](https://huggingface.co/turboderp/Qwen3.8-Flash-Next-exl3/tree/55a732e0c4c3d4614bc42b68493bb930d9b02c0a) | 100.1 GiB | 2,367 prefill at 16K and 81.2 greedy single-stream decode in the release sweep. Exclude its separate copy benchmark. |
| 2 | [Halogen 0.24.2](https://github.com/peonist-ai/halogen-flash-server/tree/bf37bb2dc55c972c9c4783968f5e1ab6954e3f85) · [HT43, ngram, drafter-r2-ht4 and tokenizer](https://huggingface.co/peonist-ai/halogen-qwen3.8-flash-next/tree/4bc204779b61bee95684b5a833dc15f01bd38575) | 102.8 GiB | [0.22.0 measurements](https://github.com/peonist-ai/halogen-flash-server/blob/bf37bb2dc55c972c9c4783968f5e1ab6954e3f85/docs/performance.md) give 2,021 prefill at 32K with cache off and 74.0 greedy decode with drafting. Recheck on 0.24.2. |
| 3 | [Gufo 0.45.0](https://github.com/gufo-org/gufo/blob/v0.45.0/docs/models/qwen3.8-flash-next.md) · [four Unsloth UD-Q4_K_XL shards](https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF/tree/f5d175de2cf7f720d45d6064019a81fcf056e986/UD-Q4_K_XL) and [incoai DFlash2 Q4_K_M](https://huggingface.co/incoai/Qwen3.8-Flash-Next-DFlash2-GGUF/tree/4f5a39be8f0a9e9a573ac9824251830a8f4096d9) | 104.0 GiB | [Gufo depth sweep](https://gufo.blog/benchmarks/qwen3-8-flash-next) shows 1,740 prefill and 35.2 decode at 32K in AR. The release guide reports 48–59 decode with drafting on newer Gorgon Halo. Treat that as a different machine. |

Disk sizes sum pinned repository file metadata, excluding unneeded variants. These estimates omit runtime installs and temporary caches. Prefill depths, samplers and prompt types differ across sources. The numbers guide test selection only.

### Why these three

* Crucible publishes results with explicit routing, quantization and sampling. Its [catalog](https://github.com/jaedync/crucible-strix-halo/blob/v0.58.2/rust/crucible-server/src/cli/catalog.rs) maps the alias to the exact pack. Select the [stock model ID](https://github.com/jaedync/crucible-strix-halo/blob/v0.58.2/docs/models/flash-next.md) `qwen3.8-flash-next` explicitly because the server also advertises Prime. Keep prompt lookup disabled. Use private ROCm if needed. If the stock pack cannot stay resident, test 3.05 as a separate fallback.
* Halogen has independent evidence on the same CPU and RAM. A [Framework Desktop study](https://github.com/chandotnet/strix-halo-notes/blob/main/posts/2026-11-24-inference-engines-compared.md) measured HT43 at 65.8 on prose and 100.6 on code with version 0.20.7. A [different 128 GB test](https://www.reddit.com/r/LocalLLM/comments/1wu0m53/benchmarks_best_engine_for_qwen_38flashnext_on/) saw only 39.3 on an older native build. Preserve the prose/code split. HT43 saves about 8 GiB over v2, important with 117 GiB visible to Linux. Use the explicit HT43 path, disable prompt cache, set one KV slot and record the drafter actually loaded. Avoid the Qwen4 launcher’s default weight path.
* Gufo is the most useful comparison against commonly downloaded weights. Bind the first shard and draft path explicitly to avoid fetching the image projector. Check the image digest, GPU support and DFlash2 activation. The project's MTP and DFlash2 rankings vary with workload. If desired later, A/B test its shared Q8 MTP head on the same shards. An additional llama.cpp control can reuse these files without another 100 GiB download.
* [libosmos](https://github.com/mrsirg97-rgb/libosmos/blob/main/docs/STRIX-HALO.md) is the space-saving reserve. Its documented IQ3_XXS test reports 45.5 with MTP and 677 prefill at 16K. That test used a different quantization. Revisit if long prompts force paging on the other three.

## Execution plan

1. **Reserve local space for one pack at a time.** Allow 125 GiB free before each download. After the Mistral runs, archive the two Mistral packs with a hash inventory and preserve their shared files on restore. Check available SSD space again. Three simultaneous Qwen packs need about 307 GiB before overhead. Avoid loading weights over SMB. At 100 MiB/s each 100 GiB transfer takes 17 minutes, plus verification.
2. **Prepare independent profiles.** Add `scripts/flash-next/` and `results/qwen3.8-flash-next/<profile>/<UTC>/`. Pin weight hashes, container digest or executable checksum, version, tokenizer, template and draft parameters. Dry-run each launch first. Use the repository lock, check port 18088, GPU users and free memory. Stop only the server the runner owns.
3. **Prove the short path.** Start one server. Verify the stock model ID and raw Qwen formatting with a closed thinking block, disable persistent prefix caching and session reuse, request greedy output, warm up once, then screen 4K prose and code. Check 128 generated tokens, zero reused input tokens, draft acceptance, actual prompt lengths, available RAM, GTT and swap deltas. Preserve failed attempts separately. If cache reporting is absent, obtain server counters before treating the run as cold.
4. **Run the publication schedule.** Three fresh servers per profile, one warm-up per launch, all six fixed prose and code inputs at 4K, 32K and 128K, one client, 128 generated tokens each. Use the common streaming timer. Retain the prompt hashes and exact per-engine input counts. Reject incomplete or cached rows. This produces 54 measured requests plus six screening requests and 12 warm-ups. No concurrent inference jobs.
5. **Validate and publish.** Check repeat stability, report median and range by case, then the median of six case medians for prefill and decode. Pin the evidence in a separate Qwen3.8 Flash-Next tab and test desktop and mobile layouts. Keep quality and KLD outside this comparison.

For scheduling, at 1,000–2,000 prefill and 40–80 decode tokens/s, roughly 336K nominal input tokens and 768 output tokens per launch imply 3–6 minutes of active inference. Nine launches take roughly 27–55 minutes before loading, screening, setup, transfers and retries. Reserve 3–5 hours with local staging and verified archive rotations. Re-estimate after the first real screen.
