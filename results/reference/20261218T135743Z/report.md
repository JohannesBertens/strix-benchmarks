# Single-request speed and matching KLD

Each rate is the median of six prompt medians. Each prompt ran once on each of three fresh servers after warm-up, with one request in flight and 128 generated tokens. This supplement ranks the remaining profiles separately. The original concurrency selection stays fixed. No concurrent rates enter this ranking.

The [machine-readable table](matrix.json) includes individual rates, ranges, input lengths, cache coverage and quality intervals. Each quality link identifies the measured target. Modes sharing an AR capture use its target score. V2 uses 10,240 positions. V1 top-5 and top-20 are separate lower bounds over 1,179 positions. Compare KL only within a protocol.

| Rank | Profile | Build | Decode tok/s | Prefill tok/s | Zero cache | KL (nats) | Top-1 | Quality |
|---:|---|---|---:|---:|---:|---:|---:|---|
| 1 | [Loom Q4_K_M MTP](../../loom/20261219T081130.652519Z/speed/summary.json) | 0.3.0 | 79.5 | 3103.7 | 18/18 | 0.079269 | 88.29% | [v2 ar](../../loom/20261219T082131.665406Z/kld/scores.json) |
| 2 | [Ciru Super AR](../../loom/20261217T044526.878730Z/speed/summary.json) | 0.3.0 | 76.7 | 3921.7 | 18/18 | 0.079826 | 87.74% | [v2 ar](../../loom/20261217T012343.177776Z/kld/scores.json) |
| 3 | [Ciru MASTERCLASS AR](../../loom/20261218T173638.253170Z/speed/summary.json) | 0.3.0 | 75.7 | 4135.4 | 18/18 | 0.079826 | 87.74% | [v2 ar](../../loom/20261217T212230.715913Z/kld/scores.json) |
| 4 | [Crucible EXL3 AR](../../crucible/20261218T173037.261450Z/speed/summary.json) | 0.45.1 | 74.4 | 4256.0 | 18/18 | 0.047888 | 91.01% | [v2 ar](../../crucible/20261217T224659.813486Z/kld/scores.json) |
| 5 | [Halogen HT4 AR](../../halogen/20261216T232853.224701Z/speed/summary.json) | 0.23.5 | 68.3 | 4039.9 | 18/18 | 0.066770 | 89.39% | [v2 ar](../../halogen/20261216T221436.895690Z/kld/scores.json) |
| 6 | [Loom UD-Q6_K_XL MTP](../../loom/20261218T230439.469157Z/speed/summary.json) | 0.3.0 | 65.8 | 3077.9 | 18/18 | 0.026612 | 93.24% | [v2 ar](../../loom/20261218T222125.037109Z/kld/scores.json) |
| 7 | [Super Roc ROCmFP4 AR](../../superroc/20261219T114540.568104Z/speed/summary.json) | 0.26.2 | 64.2 | 3437.4 | 18/18 | 0.207211 | 73.20% | [v1 top-5 ar](../../superroc/20261219T114017.788367Z/kld/scores.json) |
| 8 | [Gufo UD-Q4_K_XL AR](../../gufo/20261219T154416.618541Z/speed/summary.json) | 0.43.0 | 58.9 | 3744.4 | 18/18 | 0.040883 | 92.06% | [v2 ar](../../gufo/20261218T012223.761895Z/kld/scores.json) |
| 9 | [vLLM + libstrix GPTQ-Int4 AR](../../libstrix/20261219T163446.042484Z/speed/summary.json) | 0.3.4 | 58.1 | 3238.1 | 18/18 | 0.072383 | 89.60% | [v2 ar](../../libstrix/20261216T144808.125584Z/kld/scores.json) |
| 10 | [Loom UD-Q4_K_XL AR](../../loom/20261218T174353.191661Z/speed/summary.json) | 0.3.0 | 57.7 | 4529.7 | 18/18 | 0.041402 | 91.80% | [v2 ar](../../loom/20261218T012315.758153Z/kld/scores.json) |
| 11 | [Patched Gufo Q4 AR](../../snailgufo/20261219T171922.144854Z/speed/summary.json) | c4724bfc+379edb60 | 54.5 | 3139.8 | 18/18 | 0.039762 | 92.12% | [v2 ar](../../snailgufo/20261217T005716.592509Z/kld/scores.json) |
| 12 | [Ciru CROWN AR](../../loom/20261219T160617.947880Z/speed/summary.json) | 0.3.0 | 53.9 | 3259.5 | 18/18 | 0.027940 | 93.08% | [v2 ar](../../loom/20261216T182817.342000Z/kld/scores.json) |
| 13 | [Strix-Qwen4 Q4 AR](../../strix-qwen4/20261219T172657.139452Z/speed/summary.json) | 96959d64 | 52.5 | 1647.0 | 18/18 | 0.042713 | 91.57% | [v2 ar](../../strix-qwen4/20261217T010417.156613Z/kld/scores.json) |
| 14 | [Gufo Q8_0 AR](../../gufo/20261219T155109.715887Z/speed/summary.json) | 0.43.0 | 51.9 | 3658.8 | 18/18 | 0.025312 | 93.42% | [v2 ar](../../gufo/20261218T030237.586645Z/kld/scores.json) |
| 15 | [Loom UD-Q8_K_XL MTP](../../loom/20261218T231515.781002Z/speed/summary.json) | 0.3.0 | 51.5 | 2456.7 | 18/18 | 0.025379 | 93.30% | [v2 ar](../../loom/20261219T043932.889844Z/kld/scores.json) |
| 16 | [Abyss Q4 HQ AR](../../abyss/20261219T105121.718512Z/speed/summary.json) | d573be60 | 50.9 | 846.4 | 18/18 | 0.078294 | 88.41% | [v2 ar](../../abyss/20261217T021017.755995Z/kld/scores.json) |
| 17 | [Abyss Q4 HQ MTP](../../abyss/20261219T102600.231094Z/speed/summary.json) | d573be60 | 50.7 | 836.8 | 18/18 | 0.078294 | 88.41% | [v2 ar](../../abyss/20261217T021017.755995Z/kld/scores.json) |
| 18 | [vLLM + libstrix FP8 restored AR](../../libstrix/20261219T164705.650677Z/speed/summary.json) | 0.3.4 | 49.6 | 3442.1 | 18/18 | 0.028136 | 92.98% | [v2 ar](../../libstrix/20261216T152605.196323Z/kld/scores.json) |
| 19 | [vLLM + libstrix FP8 local AR](../../libstrix/20261219T170318.138218Z/speed/summary.json) | 0.3.4 | 49.6 | 3447.6 | 18/18 | 0.043583 | 92.42% | [v2 ar](../../libstrix/20261216T153620.290247Z/kld/scores.json) |
| 20 | [PaoAI Q4 AR](../../paoai/20261219T161924.849162Z/speed/summary.json) | 2.3.0 | 45.0 | 3457.1 | 18/18 | 0.043850 | 91.88% | [v2 ar](../../paoai/20261216T221545.795894Z/kld/scores.json) |
| 21 | [Gufo UD-Q8_K_XL AR](../../gufo/20261219T155827.659791Z/speed/summary.json) | 0.43.0 | 44.8 | 3530.0 | 18/18 | 0.025337 | 93.35% | [v2 ar](../../gufo/20261218T031840.973248Z/kld/scores.json) |
| 22 | [llama.cpp UD-Q4_K_XL MTP](../../llama.cpp/20261219T063220.970106Z/speed/summary.json) | 1.2.0 | 44.7 | 759.2 | 18/18 | 0.043606 | 91.64% | [v2 ar](../../llama.cpp/20261216T232634.169600Z/kld/scores.json) |
| 23 | [halo-box/strix-llama.cpp Q4 AR](../../strix-llama/20261219T175412.123585Z/speed/summary.json) | b13753 | 41.8 | 2353.6 | 18/18 | 0.040418 | 91.71% | [v2 ar](../../strix-llama/20261217T224615.663687Z/kld/scores.json) |
| 24 | [PaoAI Q8 AR](../../paoai/20261219T162652.866746Z/speed/summary.json) | 2.3.0 | 41.0 | 3313.1 | 18/18 | 0.025987 | 93.57% | [v2 ar](../../paoai/20261218T053748.980526Z/kld/scores.json) |
| 25 | [llama.cpp Q8_0 MTP](../../llama.cpp/20261219T143319.615349Z/speed/summary.json) | 1.2.0 | 40.5 | 761.4 | 18/18 | 0.028162 | 93.16% | [v2 ar](../../llama.cpp/20261219T152728.269993Z/kld/scores.json) |
| 26 | [Brane G34Mix MTP](../../brane/20261219T111543.772515Z/speed/summary.json) | e0174b09 | 39.3 | 1432.7 | 0/18 | 0.337260 | 75.87% | [v2 ar](../../brane/20261217T011157.446492Z/kld/scores.json) |
| 27 | [Hon6 Q4 AR](../../hon6/20261219T174440.697532Z/speed/summary.json) | 7c144af9 | 37.3 | 2946.9 | 18/18 | 0.051580 | 91.18% | [v2 ar](../../hon6/20261216T223103.144880Z/kld/scores.json) |
| 28 | [llama.cpp UD-Q4_K_XL AR](../../llama.cpp/20261219T072331.964478Z/speed/summary.json) | 1.2.0 | 36.2 | 791.0 | 18/18 | 0.043606 | 91.64% | [v2 ar](../../llama.cpp/20261216T232634.169600Z/kld/scores.json) |
| 29 | [gfx1151 fork Q4 DFlash2](../../gfx1151/20261219T085959.126406Z/speed/summary.json) | 59b7165+4bf73a8a | 34.9 | 1227.4 | 18/18 | 0.044258 | 91.65% | [v2 ar](../../gfx1151/20261216T223446.908697Z/kld/scores.json) |
| 30 | [gfx1151 fork Q4 AR](../../gfx1151/20261219T091828.014663Z/speed/summary.json) | 59b7165+4bf73a8a | 34.8 | 1296.9 | 18/18 | 0.044258 | 91.65% | [v2 ar](../../gfx1151/20261216T223446.908697Z/kld/scores.json) |
| 31 | [llama.cpp Q8_0 AR](../../llama.cpp/20261219T180458.901415Z/speed/summary.json) | 1.2.0 | 34.1 | 800.0 | 18/18 | 0.028162 | 93.16% | [v2 ar](../../llama.cpp/20261219T152728.269993Z/kld/scores.json) |
| 32 | [llama.cpp Q8_0 DFlash2](../../llama.cpp/20261219T115322.336546Z/speed/summary.json) | 1.2.0 | 30.8 | 809.9 | 18/18 | 0.028162 | 93.16% | [v2 ar](../../llama.cpp/20261219T152728.269993Z/kld/scores.json) |
| 33 | [llama.cpp UD-Q4_K_XL DFlash2](../../llama.cpp/20261219T054302.486837Z/speed/summary.json) | 1.2.0 | 30.7 | 798.1 | 18/18 | 0.043606 | 91.64% | [v2 ar](../../llama.cpp/20261216T232634.169600Z/kld/scores.json) |
| 34 | [libosmos FP8 AR](../../libosmos/20261219T153242.338584Z/speed/summary.json) | 0.31.2 | 30.4 | 2308.8 | 18/18 | 0.028872 | 92.82% | [v2 ar](../../libosmos/20261218T033821.013646Z/kld/scores.json) |
| 35 | [llama.cpp UD-Q8_K_XL AR](../../llama.cpp/20261219T185701.438720Z/speed/summary.json) | 1.2.0 | 25.1 | 784.2 | 18/18 | 0.025987 | 93.37% | [v2 ar](../../llama.cpp/20261219T152914.289003Z/kld/scores.json) |
| 36 | [llama.cpp UD-Q8_K_XL MTP](../../llama.cpp/20261219T133737.797318Z/speed/summary.json) | 1.2.0 | 24.3 | 746.7 | 18/18 | 0.025987 | 93.37% | [v2 ar](../../llama.cpp/20261219T152914.289003Z/kld/scores.json) |
| 37 | [Brane G34Mix AR](../../brane/20261219T100042.395414Z/speed/summary.json) | e0174b09 | 21.3 | 1442.0 | 0/18 | 0.337260 | 75.87% | [v2 ar](../../brane/20261217T011157.446492Z/kld/scores.json) |
| 38 | [llama.cpp UD-Q8_K_XL DFlash2](../../llama.cpp/20261219T124509.903865Z/speed/summary.json) | 1.2.0 | 19.1 | 804.0 | 18/18 | 0.025987 | 93.37% | [v2 ar](../../llama.cpp/20261219T152914.289003Z/kld/scores.json) |
