# December 20 release screen

34 independent speed launches on gfx1151. Each ran one warm-up, then 3,669 prose and 5,079 code tokens in the fixed 4K suite. Each response had 128 output tokens and zero reported cached tokens. Rates are client tokens/s. Parentheses show the range around the median for repeated launches. Single launches are preliminary.

Mixed enables Halogen’s optional DFlash2 block drafter alongside MTP. Other Halogen runs disable it. AR matches count exact completion strings against the same release’s serial run over both prompts. A dash means no serial control. No KL divergence was measured.

| Engine | Version | Mode | Prose decode | Code decode | Prose prefill | Code prefill | AR matches | Runs |
|---|---|---|---:|---:|---:|---:|---:|---|
| crucible | 0.45.1 | dflash2 | 88.1 | 177.6 | 4177.3 | 4327.5 | — | [1](../../crucible/20261220T154810.716500Z/speed/speed.jsonl) |
| crucible | 0.46.0 | dflash2 | 97.3 | 181.8 | 4170.5 | 4329.7 | — | [1](../../crucible/20261220T154748.239006Z/speed/speed.jsonl) |
| crucible | 0.46.1 | dflash2 | 97.1 | 181.9 | 4174.0 | 4332.3 | — | [1](../../crucible/20261220T154727.565349Z/speed/speed.jsonl) |
| crucible | 0.46.2 | dflash2 | 97.3 | 181.7 | 4142.8 | 4338.6 | — | [1](../../crucible/20261220T154706.835164Z/speed/speed.jsonl) |
| crucible | 0.46.3 | dflash2 | 97.3 | 181.6 | 4139.2 | 4335.9 | — | [1](../../crucible/20261220T154646.163994Z/speed/speed.jsonl) |
| crucible | 0.46.4 | dflash2 | 97.2 | 180.8 | 4170.5 | 4323.1 | — | [1](../../crucible/20261220T154625.472250Z/speed/speed.jsonl) |
| crucible | 0.46.5 | dflash2 | 96.8 | 181.6 | 4149.5 | 4300.4 | — | [1](../../crucible/20261220T154604.781968Z/speed/speed.jsonl) |
| crucible | 0.46.6 | dflash2 | 96.1 | 181.8 | 4150.8 | 4337.9 | — | [1](../../crucible/20261220T154543.926151Z/speed/speed.jsonl) |
| crucible | 0.46.7 | dflash2 | 96.2 | 181.8 | 4179.2 | 4326.3 | — | [1](../../crucible/20261220T154523.214243Z/speed/speed.jsonl) |
| crucible | 0.46.8 | dflash2 | 97.3 | 181.7 | 4176.6 | 4325.6 | — | [1](../../crucible/20261220T154502.518128Z/speed/speed.jsonl) |
| crucible | 0.47.0 | dflash2 | 97.2 | 181.7 | 3617.9 | 4327.9 | — | [1](../../crucible/20261220T154441.657924Z/speed/speed.jsonl) |
| crucible | 0.48.0 | dflash2 | 97.3 | 181.6 | 4171.8 | 4333.5 | — | [1](../../crucible/20261220T154418.945777Z/speed/speed.jsonl) |
| crucible | 0.48.1 | dflash2 | 97.0 | 181.8 | 4161.8 | 4316.6 | — | [1](../../crucible/20261220T154356.370813Z/speed/speed.jsonl) |
| crucible | 0.49.0 | dflash2 | 89.4 | 180.6 | 4178.3 | 4326.9 | — | [1](../../crucible/20261220T154333.538452Z/speed/speed.jsonl) |
| crucible | 0.50.0 | dflash2 | 98.9 | 181.7 | 3958.8 | 4063.1 | — | [1](../../crucible/20261220T154310.774240Z/speed/speed.jsonl) |
| crucible | 0.51.0 | dflash2 | 99.0 | 181.9 | 3977.3 | 4061.5 | — | [1](../../crucible/20261220T154248.009051Z/speed/speed.jsonl) |
| crucible | 0.51.1 | dflash2 | 98.6 | 181.8 | 3973.7 | 4070.5 | — | [1](../../crucible/20261220T154225.259157Z/speed/speed.jsonl) |
| crucible | 0.51.2 | ar | 72.2 | 74.9 | 4028.0 | 4102.0 | — | [1](../../crucible/20261220T154943.433572Z/speed/speed.jsonl) |
| crucible | 0.51.2 | dflash2 | 92.3 (91.3–98.6) | 181.0 (163.3–181.8) | 3958.4 (2879.0–3972.6) | 3915.0 (3708.1–4064.6) | 0/6 | [1](../../crucible/20261220T153855.069055Z/speed/speed.jsonl) [2](../../crucible/20261220T155540.155285Z/speed/speed.jsonl) [3](../../crucible/20261220T155603.187984Z/speed/speed.jsonl) |
| crucible | 0.51.2 | mtp | 96.3 | 130.6 | 3945.1 | 4002.4 | 0/2 | [1](../../crucible/20261220T153959.015967Z/speed/speed.jsonl) |
| halogen | 0.23.5 | mtp | 102.1 | 185.5 | 3844.2 | 4256.9 | — | [1](../../halogen/20261220T154200.716724Z/speed/speed.jsonl) |
| halogen | 0.23.6 | mtp | 101.9 | 186.3 | 4039.1 | 3858.6 | — | [1](../../halogen/20261220T154136.107766Z/speed/speed.jsonl) |
| halogen | 0.23.7 | mtp | 77.5 | 181.3 | 4045.3 | 4249.6 | — | [1](../../halogen/20261220T154111.208475Z/speed/speed.jsonl) |
| halogen | 0.23.8 | mtp | 99.0 | 179.1 | 4115.7 | 4447.8 | — | [1](../../halogen/20261220T154046.672542Z/speed/speed.jsonl) |
| halogen | 0.23.9 | mtp | 99.2 | 178.4 | 4118.3 | 4457.4 | — | [1](../../halogen/20261220T154020.136621Z/speed/speed.jsonl) |
| halogen | 0.23.10 | ar | 70.2 | 70.2 | 4486.2 | 4603.4 | — | [1](../../halogen/20261220T154918.044808Z/speed/speed.jsonl) |
| halogen | 0.23.10 | mixed | 99.2 (94.8–99.4) | 175.7 (168.4–175.8) | 4104.1 (4002.7–4118.4) | 4391.3 (4112.9–4406.3) | 6/6 | [1](../../halogen/20261220T153932.463981Z/speed/speed.jsonl) [2](../../halogen/20261220T154855.391751Z/speed/speed.jsonl) [3](../../halogen/20261220T155006.989097Z/speed/speed.jsonl) |
| halogen | 0.23.10 | mtp | 98.7 (76.9–99.2) | 178.6 (153.0–179.1) | 4152.8 (3083.6–4154.0) | 4418.2 (3899.4–4431.4) | 6/6 | [1](../../halogen/20261220T153745.226746Z/speed/speed.jsonl) [2](../../halogen/20261220T154832.554434Z/speed/speed.jsonl) [3](../../halogen/20261220T155029.775125Z/speed/speed.jsonl) |

## Changes in generated text

- crucible dflash2 changed on prose and code from 0.49.0 to 0.50.0.
- halogen mtp changed on prose from 0.23.7 to 0.23.8.

## Short concurrent workload

Each cell shows aggregate decode / end-to-end tokens per second and observed peak overlap out of offered clients. For multiple waves the overlap is the minimum peak. Output totals are by concurrency, with a maximum of 4,096 tokens per group. TTFT is median time to first token at C8 in seconds. The last column counts requests reporting a cache hit and requests without counters.

| Engine | Version | Mode | C2 | C4 | C8 | Output C2 / C4 / C8 | C8 TTFT | Cached / unknown |
|---|---|---|---:|---:|---:|---:|---:|---:|
| [halogen](../../halogen/20261220T155052.375215Z/waves/scores.jsonl) | 0.23.10 | mtp | 129.9 / 117.5 (2/2) | 173.3 / 163.1 (4/4) | 205.6 / 198.2 (8/8) | 3818 / 4096 / 4096 | 3.65 | 0 / 0 |
| [halogen](../../halogen/20261220T155229.357564Z/waves/scores.jsonl) | 0.23.10 | mixed | 153.2 / 136.5 (2/2) | 186.7 / 174.0 (4/4) | 234.0 / 224.5 (8/8) | 3818 / 4096 / 4096 | 3.63 | 0 / 0 |
| [crucible](../../crucible/20261220T155358.696807Z/waves/scores.jsonl) | 0.51.2 | dflash2 | 138.9 / 124.0 (2/2) | 165.3 / 155.4 (4/4) | 159.8 / 154.7 (8/8) | 3756 / 4096 / 3747 | 4.05 | 0 / 0 |
| [halogen](../../halogen/20261220T155624.994994Z/waves/scores.jsonl) | 0.23.5 | mtp | 139.3 / 126.0 (2/2) | 167.1 / 157.4 (4/4) | 206.2 / 198.4 (8/8) | 4096 / 4096 / 3944 | 3.71 | 0 / 0 |
