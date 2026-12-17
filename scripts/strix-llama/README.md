# halo-box/strix-llama.cpp

This is [Halo Box's fork](https://github.com/halo-box/strix-llama.cpp/tree/b13753),
pinned at b13753 (`0d74e79f9a7c06806e15ae029ca9e3b841b21031`). Its server and
KLD library are built together, independently of upstream llama.cpp.
The [December 17 baseline](../../results/strix-llama/20261217T021240.616577Z/speed/summary.json)
used b13721.

```bash
scripts/llama.cpp/build-fork.sh strix-llama
for mode in dflash2 mtp ar; do
  MODE="$mode" QUANT=q4 scripts/strix-llama/benchmark.sh speed
done
MODE=ar QUANT=q4 scripts/strix-llama/benchmark.sh kld
```

All three modes use one GPU session, the same UD-Q4_K_XL target and
262,144 context. MTP uses the target's draft layers. DFlash2 requires
`$MODELS/gufo-dflash2/Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf`.
The [shared launcher settings](../common/env.sh) resolve the model files.
The native teacher-forced v2 score describes the target in AR mode.
