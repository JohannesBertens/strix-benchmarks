# Single-client speed on Strix Halo, 28 December 2026

All 54 new measurements match the prompt hashes in their respective comparison runs. Each server generated 128 tokens per measured request and reported zero cached input tokens. Three fresh launches each covered six fixed prose and code cases. The figures below are medians of the six per-case medians in tokens per second. No client requests overlapped. These tests include reasoning output. They measure neither task quality nor KLD.

| Model | New configuration | Decode | Prefill | Previous decode leader | Decode change | Prefill change |
|---|---|---:|---:|---|---:|---:|
| Qwen3.8 Flash-Next | [FAF 2.3.1 stock, MTP-7](../results/qwen3.8-flash-next/faf/speed.json) | 78.65 | 1,947 | [Halogen HT43](../results/qwen3.8-flash-next/speed.json) | −4.3% | −5.6% |
| Hy4.1 Flash | [libosmos 0.38.5 lossless INT4, DFly2.1](../results/hy41/hy-osmos/speed.json) | 39.07 | 735 | [WarpGrid FITQ 2.0](../results/hy41/speed.json) | −21.3% | −17.1% |
| DeepSeek V4.1 Flash 1214 | [Loom 0.3.0 Mia EXL3 1.55 bpw, target only](../results/deepseek-1214/ds-loom/speed.json) | 24.92 | 836 | [HTR 1.55 bpw, DSpark-5](../results/deepseek-1214/speed.json) | −42.0% | +21.5% |

## Interpretation

- FAF finished second overall for Qwen. It decoded the longest code fixture at 106.38 tok/s versus 104.10 for Halogen. The initial attempt reused 24,576 and 40,960 tokens on the longest cases. That capture was excluded. The clean run disables both the prompt cache and GPU prefix index. Other model transfers and checksums were paused during the final run.
- Hy4.1 used all 2,304 generated tokens on reasoning across 18 requests. Its speed does not establish how quickly users would see a final answer. The next useful comparison is the matched Light suite on libosmos to investigate the existing WarpGrid result.
- DeepSeek Loom generated its first token on the 148,601-token code input after 183.59 seconds versus 235.23 for HTR. HTR decoded faster overall. The draft-enabled Loom warm-up tripped the memory watchdog. The measured configuration omits the draft weights and uses the same full target. Quantization, draft mode and engine all differ between these two configurations.

[Reproduction instructions](../scripts/alternatives/README.md) · [Qwen evidence](../results/qwen3.8-flash-next/faf/20261228T161548.276748Z/run.json) · [Hy4.1 evidence](../results/hy41/hy-osmos/20261228T163440.759846Z/run.json) · [DeepSeek evidence](../results/deepseek-1214/ds-loom/20261228T175420.395278Z/run.json)
