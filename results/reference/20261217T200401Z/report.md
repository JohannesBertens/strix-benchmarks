# Single-request speed and matching KLD

Each rate is the median of six prompt medians. Each prompt ran once on each of three fresh servers after warm-up, with one request in flight and 128 generated tokens. The top ten rows form the shortlist for later concurrency tests. No concurrent rates enter this ranking.

The [machine-readable table](matrix.json) includes individual rates, ranges, input lengths, cache coverage and quality intervals. Each quality link identifies the measured target. Modes sharing an AR capture use its target score. V2 uses 10,240 positions. V1 top-5 and top-20 are separate lower bounds over 1,179 positions. Compare KL only within a protocol.

| Rank | Profile | Build | Decode tok/s | Prefill tok/s | Zero cache | KL (nats) | Top-1 | Quality |
|---:|---|---|---:|---:|---:|---:|---:|---|
| 1 | [Crucible EXL3 DFlash2](../../crucible/20261217T220241.902116Z/speed/summary.json) | 0.45.1 | 136.9 | 4219.2 | 18/18 | 0.047888 | 91.01% | [v2 ar](../../crucible/20261217T224659.813486Z/kld/scores.json) |
| 2 | [Halogen HT4 MTP](../../halogen/20261217T221459.767357Z/speed/summary.json) | 0.23.5 | 132.6 | 3992.9 | 18/18 | 0.066770 | 89.39% | [v2 ar](../../halogen/20261216T221436.895690Z/kld/scores.json) |
| 3 | [Ciru Super DFlash2](../../loom/20261218T000728.165993Z/speed/summary.json) | 0.3.0 | 132.5 | 3918.7 | 18/18 | 0.079826 | 87.74% | [v2 ar](../../loom/20261217T012343.177776Z/kld/scores.json) |
| 4 | [Ciru MASTERCLASS DFlash2](../../loom/20261217T210800.724329Z/speed/summary.json) | 0.3.0 | 127.7 | 4081.5 | 18/18 | 0.079826 | 87.74% | [v2 ar](../../loom/20261217T212230.715913Z/kld/scores.json) |
| 5 | [Crucible EXL3 MTP](../../crucible/20261217T220839.617434Z/speed/summary.json) | 0.45.1 | 124.7 | 4132.7 | 18/18 | 0.047888 | 91.01% | [v2 ar](../../crucible/20261217T224659.813486Z/kld/scores.json) |
| 6 | [Ciru Super MTP](../../loom/20261218T001336.011214Z/speed/summary.json) | 0.3.0 | 124.5 | 3803.3 | 18/18 | 0.079826 | 87.74% | [v2 ar](../../loom/20261217T012343.177776Z/kld/scores.json) |
| 7 | [Ciru MASTERCLASS MTP](../../loom/20261217T211518.692842Z/speed/summary.json) | 0.3.0 | 123.5 | 3946.3 | 18/18 | 0.079826 | 87.74% | [v2 ar](../../loom/20261217T212230.715913Z/kld/scores.json) |
| 8 | [Loom UD-Q4_K_XL DFlash2](../../loom/20261217T232927.239017Z/speed/summary.json) | 0.3.0 | 118.4 | 4154.7 | 18/18 | 0.041402 | 91.80% | [v2 ar](../../loom/20261218T012315.758153Z/kld/scores.json) |
| 9 | [CiruHalo Fast102 MTP](../../loom/20261217T234050.614538Z/speed/summary.json) | 0.3.0 | 115.5 | 3702.7 | 18/18 | 0.066332 | 89.85% | [v2 ar](../../loom/20261218T015754.937544Z/kld/scores.json) |
| 10 | [Loom UD-Q4_K_XL Auto](../../loom/20261217T234817.596899Z/speed/summary.json) | 0.3.0 | 106.5 | 4200.9 | 18/18 | 0.041402 | 91.80% | [v2 ar](../../loom/20261218T012315.758153Z/kld/scores.json) |
| 11 | [Loom UD-Q4_K_XL MTP](../../loom/20261217T233513.448587Z/speed/summary.json) | 0.3.0 | 106.2 | 4202.2 | 18/18 | 0.041402 | 91.80% | [v2 ar](../../loom/20261218T012315.758153Z/kld/scores.json) |
| 12 | [Gufo UD-Q4_K_XL DFlash2](../../gufo/20261217T235353.318141Z/speed/summary.json) | 0.43.0 | 103.6 | 3724.5 | 18/18 | 0.040883 | 92.06% | [v2 ar](../../gufo/20261218T012223.761895Z/kld/scores.json) |
| 13 | [Gufo UD-Q4_K_XL MTP](../../gufo/20261218T000035.069694Z/speed/summary.json) | 0.43.0 | 103.5 | 3561.5 | 18/18 | 0.040883 | 92.06% | [v2 ar](../../gufo/20261218T012223.761895Z/kld/scores.json) |
| 14 | [Super Roc ROCmFP4 Auto (DFlash2 + MTP)](../../superroc/20261217T205453.489212Z/speed/summary.json) | 0.26.2 | 98.5 | 3518.0 | 18/18 | 0.207975 | 72.35% | [v1 top-5 auto](../../superroc/20261217T210236.530302Z/kld/scores.json) |
| 15 | [Super Roc ROCmFP4 MTP](../../superroc/20261218T002103.956806Z/speed/summary.json) | 0.26.2 | 92.2 | 3214.3 | 18/18 | 0.207211 | 73.20% | [v1 top-5 mtp](../../superroc/20261218T011618.072982Z/kld/scores.json) |
| 16 | [Gufo Q8_0 DFlash2](../../gufo/20261218T030357.350186Z/speed/summary.json) | 0.43.0 | 91.9 | 3649.0 | 18/18 | 0.025312 | 93.42% | [v2 ar](../../gufo/20261218T030237.586645Z/kld/scores.json) |
| 17 | [Strix-Qwen4 Q4 MTP](../../strix-qwen4/20261218T005804.048102Z/speed/summary.json) | 96959d64 | 91.8 | 1561.3 | 18/18 | 0.042713 | 91.57% | [v2 ar](../../strix-qwen4/20261217T010417.156613Z/kld/scores.json) |
| 18 | [Ciru CROWN DFlash2](../../loom/20261218T023649.602835Z/speed/summary.json) | 0.3.0 | 91.8 | 3330.8 | 18/18 | 0.027940 | 93.08% | [v2 ar](../../loom/20261216T182817.342000Z/kld/scores.json) |
| 19 | [Gufo UD-Q8_K_XL DFlash2](../../gufo/20261218T031956.944148Z/speed/summary.json) | 0.43.0 | 90.9 | 3552.1 | 18/18 | 0.025337 | 93.35% | [v2 ar](../../gufo/20261218T031840.973248Z/kld/scores.json) |
| 20 | [FastAsFuck Q5HT4 MTP](../../fastasfuck/20261217T200401.389983Z/speed/summary.json) | 1.8.0 | 89.7 | 3168.4 | 18/18 | 0.129472 | 82.44% | [v1 top-20 mtp](../../fastasfuck/20261217T202029.887349Z/kld/scores.json) |
| 21 | [Ciru CROWN MTP](../../loom/20261218T024539.049036Z/speed/summary.json) | 0.3.0 | 89.5 | 3247.7 | 18/18 | 0.027940 | 93.08% | [v2 ar](../../loom/20261216T182817.342000Z/kld/scores.json) |
| 22 | [Gufo Q8_0 MTP](../../gufo/20261218T025516.634483Z/speed/summary.json) | 0.43.0 | 87.8 | 3412.1 | 18/18 | 0.025312 | 93.42% | [v2 ar](../../gufo/20261218T030237.586645Z/kld/scores.json) |
| 23 | [Patched Gufo Q4 MTP](../../snailgufo/20261218T002923.748998Z/speed/summary.json) | c4724bfc+379edb60 | 86.2 | 2947.3 | 18/18 | 0.039762 | 92.12% | [v2 ar](../../snailgufo/20261217T005716.592509Z/kld/scores.json) |
| 24 | [CiruHalo Ultra MTP](../../loom/20261218T033942.026972Z/speed/summary.json) | 0.3.0 | 84.3 | 3533.2 | 18/18 | 0.026015 | 93.41% | [v2 ar](../../loom/20261218T035027.599420Z/kld/scores.json) |
| 25 | [Gufo UD-Q8_K_XL MTP](../../gufo/20261218T031057.654465Z/speed/summary.json) | 0.43.0 | 70.7 | 3385.7 | 18/18 | 0.025337 | 93.35% | [v2 ar](../../gufo/20261218T031840.973248Z/kld/scores.json) |
| 26 | [vLLM + libstrix GPTQ-Int4 MTP](../../libstrix/20261218T043307.299501Z/speed/summary.json) | 0.3.4 | 70.6 | 3204.1 | 18/18 | 0.072383 | 89.60% | [v2 ar](../../libstrix/20261216T144808.125584Z/kld/scores.json) |
| 27 | [PaoAI Q4 MTP](../../paoai/20261218T052156.471185Z/speed/summary.json) | 2.3.0 | 70.3 | 3199.0 | 18/18 | 0.043850 | 91.88% | [v2 ar](../../paoai/20261216T221545.795894Z/kld/scores.json) |
| 28 | [PaoAI Q8 MTP](../../paoai/20261218T052943.739589Z/speed/summary.json) | 2.3.0 | 67.9 | 3158.6 | 18/18 | 0.025987 | 93.57% | [v2 ar](../../paoai/20261218T053748.980526Z/kld/scores.json) |
| 29 | [vLLM + libstrix FP8 restored MTP](../../libstrix/20261218T044703.387019Z/speed/summary.json) | 0.3.4 | 64.8 | 3257.5 | 18/18 | 0.028136 | 92.98% | [v2 ar](../../libstrix/20261216T152605.196323Z/kld/scores.json) |
| 30 | [FastAsFuck Q5HT4 AR](../../fastasfuck/20261217T201217.501237Z/speed/summary.json) | 1.8.0 | 63.4 | 3205.0 | 18/18 | 0.129472 | 82.44% | [v1 top-20 ar](../../fastasfuck/20261217T202716.207207Z/kld/scores.json) |
| 31 | [vLLM + libstrix FP8 local MTP](../../libstrix/20261218T050356.959276Z/speed/summary.json) | 0.3.4 | 60.5 | 3287.2 | 18/18 | 0.043583 | 92.42% | [v2 ar](../../libstrix/20261216T153620.290247Z/kld/scores.json) |
| 32 | [libosmos FP8 MTP](../../libosmos/20261218T032714.354245Z/speed/summary.json) | 0.31.2 | 56.6 | 2307.7 | 18/18 | 0.028872 | 92.82% | [v2 ar](../../libosmos/20261218T033821.013646Z/kld/scores.json) |
| 33 | [halo-box/strix-llama.cpp Q4 MTP](../../strix-llama/20261217T223513.000683Z/speed/summary.json) | b13753 | 55.6 | 2220.8 | 18/18 | 0.040418 | 91.71% | [v2 ar](../../strix-llama/20261217T224615.663687Z/kld/scores.json) |
| 34 | [Hon6 Q4 MTP](../../hon6/20261218T004725.050400Z/speed/summary.json) | 7c144af9 | 55.4 | 2352.2 | 18/18 | 0.051580 | 91.18% | [v2 ar](../../hon6/20261216T223103.144880Z/kld/scores.json) |
| 35 | [gfx1151 fork Q4 MTP](../../gfx1151/20261218T053854.591611Z/speed/summary.json) | 59b7165+4bf73a8a | 49.6 | 1158.4 | 18/18 | 0.044258 | 91.65% | [v2 ar](../../gfx1151/20261216T223446.908697Z/kld/scores.json) |
| 36 | [Hon6 Q4 DFlash2](../../hon6/20261218T003704.122679Z/speed/summary.json) | 7c144af9 | 43.7 | 2487.3 | 18/18 | 0.051580 | 91.18% | [v2 ar](../../hon6/20261216T223103.144880Z/kld/scores.json) |
| 37 | [halo-box/strix-llama.cpp Q4 DFlash2](../../strix-llama/20261217T222248.099151Z/speed/summary.json) | b13753 | 36.2 | 2180.7 | 18/18 | 0.040418 | 91.71% | [v2 ar](../../strix-llama/20261217T224615.663687Z/kld/scores.json) |
