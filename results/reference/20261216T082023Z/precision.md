# libstrix FP8 precision on Strix Halo

All six runs used the same Qwen/Qwen4-35B-A3B-FP8-mtp1207 weights, strix-vllm 0.3.4 (vLLM a56a791f4b, libstrix b74f33b5e1), AR, prefix caching disabled, one request at a time. Each run scored 512 positions in each of 20 teacher-forced windows of 808–1,135 tokens. The metric is v2 Transformers BF16 teacher KL in nats on the teacher's 200 IDs plus tail. Intervals use 10,000 paired window bootstrap draws with seed 0.

| Capture | KV | Expert path | Attention dispatch | KL | Top-1 agreement | Target NLL |
|---|---|---|---|---:|---:|---:|
| baseline | fp8 | raw | default | 0.045716 | 91.90% | 1.950159 |
| bf16kv | auto | raw | default | 0.043583 | 92.42% | 1.946693 |
| staged | fp8 | staged | default | 0.045103 | 92.14% | 1.948805 |
| combined | auto | staged | default | 0.044891 | 92.15% | 1.950286 |
| fp8rows | fp8 | raw | rows | 0.045427 | 91.81% | 1.949962 |
| bf16rows | auto | raw | rows | 0.043870 | 92.31% | 1.948060 |

Use scripts/libstrix/start.sh kld with MODE=ar and QUANT=fp8 as the starting point. KV is the --kv-cache-dtype argument. Auto resolves to BF16 here. Staged sets STRIX_DISABLE=moe_fp8_raw. Rows sets STRIX_QSA_MIN_ROWS=128 and STRIX_QSA_UNION_MAX_TOKENS=0 together. See each work/plan.json for container arguments, work/lib.py for the prompt-logits hook, work/controls for the traced cases and scores.json for per-window and paired data. The bf16kv run used the logits hook alone. The traced baseline projection matched the prior lib-fp8 projection byte for byte. All 61,440 top-1 IDs matched the HTTP prompt scores, maximum absolute target log probability difference was under 0.000006 and all cache hit counts were zero.

## Observations

- The backend inventory reports 475 BF16 linear modules, an FP8 PLE embedding, 40 routed expert layers, 30 GDN attention layers and 10 QSA attention layers. The cache toggle changes main QSA KV storage. FP8 here is E4M3FN with unit scales.
- All 800 measured baseline expert calls selected GEMM route 2 with raw and raw_w2 enabled, BF16 hidden states and FP8 weights. The [dispatcher](https://github.com/asf0/libstrix/blob/b74f33b5e1/csrc/dispatch/moe_fp8_int8.cpp#L255-L294) converts inputs and the intermediate to FP16 on that path. The raw kernel uses FP32 accumulation. Disabling raw changes the GEMM implementation too. With FP8 KV, staged minus baseline was −0.000613 [−0.001976, +0.000646].
- The [QSA dispatcher](https://github.com/asf0/libstrix/blob/b74f33b5e1/python/strix_vllm/qwen4_exp.py#L1370-L1445) chose qsa_decode_fp8 for 16 short prompts and qsa_union_attn_bf16 for four at or above 1,024 tokens. The [GQA 8 decode source](https://github.com/asf0/libstrix/blob/b74f33b5e1/csrc/attn/qsa_decode_fp8.hip#L375-L381) defaults to FP16 math. Union uses an FP16 copy for FP8 KV. Forced rows widens FP8 pages to BF16 before the same BF16 attention kernel in both arms. The rows traces confirmed 200 calls per arm.
- With raw experts and default dispatch, BF16 KV minus FP8 KV was −0.002133 [−0.003530, −0.000665]. Holding the rows kernel fixed gave −0.001558 [−0.002554, −0.000691]. BF16 KV won 16 of 20 windows in each comparison. The effect depends on the expert path. Combining staged experts with BF16 KV gave no clear advantage over baseline.
- Gufo Q4 from 20261216T064754Z scored 0.040883. The remaining bf16kv minus Q4 difference was +0.002699 [−0.002047, +0.008326]. This cannot isolate checkpoint quality. To test weights alone, compare both checkpoints under one implementation with matched cache and arithmetic. Long-context generation, throughput and memory capacity were outside these tests.
