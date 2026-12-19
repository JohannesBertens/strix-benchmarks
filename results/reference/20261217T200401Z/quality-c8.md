# Eight clients on five lower-divergence profiles

The selection covers Gufo’s two fastest Q8 configurations in the [original matrix](report.md), both Ciru CROWN modes and CiruHalo Ultra MTP. These five extend the [speed shortlist](repeatability.md). Each workload uses three independent launches per profile. Each launch runs four C2 waves and two C4 waves before one C8 wave.

Each fresh KL v2 capture compares 10,240 teacher-forced positions across 20 windows with Transformers BF16. CROWN shares its AR target between two modes. KL describes the target, while speed comes from the speculative server. The [full results](quality-c8.json) include all three concurrency levels, cache reports and latency.

## 32,768 in / 2,048 out

Rates show the median and range in tokens/s. Overlap is the lowest peak across three C8 waves. Hits and missing counts cover 24 requests.

| Profile | KL v2 | Decode | End-to-end | Overlap | Hits / unknown | Runs |
|---|---:|---:|---:|---:|---:|---|
| Ciru CROWN DFlash2 | [0.027940](../../loom/20261219T035512.597540Z/kld/scores.json) | 163.17 (158.34–165.97) | 113.73 (111.33–114.75) | 8/8 | 0 / 0 | [1](../../loom/20261218T234632.804376Z/waves/scores.jsonl) · [2](../../loom/20261219T012146.041465Z/waves/scores.jsonl) · [3](../../loom/20261219T021344.380890Z/waves/scores.jsonl) |
| Ciru CROWN MTP | [0.027940](../../loom/20261219T035512.597540Z/kld/scores.json) | 140.97 (139.68–142.95) | 102.66 (101.85–103.60) | 8/8 | 0 / 0 | [1](../../loom/20261218T235525.919730Z/waves/scores.jsonl) · [2](../../loom/20261219T011231.346679Z/waves/scores.jsonl) · [3](../../loom/20261219T022229.016611Z/waves/scores.jsonl) |
| Gufo Q8_0 DFlash2 | [0.025312](../../gufo/20261219T030829.791211Z/kld/scores.json) | 115.88 (115.54–116.04) | 109.02 (107.93–109.04) | 8/8 | 0 / 0 | [1](../../gufo/20261218T233817.410092Z/waves/scores.jsonl) · [2](../../gufo/20261219T013027.910831Z/waves/scores.jsonl) · [3](../../gufo/20261219T020528.175883Z/waves/scores.jsonl) |
| Gufo UD-Q8_K_XL DFlash2 | [0.025337](../../gufo/20261219T030946.790181Z/kld/scores.json) | 105.95 (105.76–106.25) | 99.85 (99.81–100.01) | 8/8 | 0 / 0 | [1](../../gufo/20261219T000436.999461Z/waves/scores.jsonl) · [2](../../gufo/20261219T010333.072307Z/waves/scores.jsonl) · [3](../../gufo/20261219T023135.651278Z/waves/scores.jsonl) |
| CiruHalo Ultra MTP | [0.026015](../../loom/20261219T031152.837549Z/kld/scores.json) | 80.40 (80.31–80.55) | 76.97 (76.94–77.16) | 1/8 | 0 / 0 | [1](../../loom/20261219T001335.316944Z/waves/scores.jsonl) · [2](../../loom/20261219T005158.004036Z/waves/scores.jsonl) · [3](../../loom/20261219T024033.625431Z/waves/scores.jsonl) |

## 3,182 in / 512 out

Rates show the median and range in tokens/s. Overlap is the lowest peak across three C8 waves. Hits and missing counts cover 24 requests.

| Profile | KL v2 | Decode | End-to-end | Overlap | Hits / unknown | Runs |
|---|---:|---:|---:|---:|---:|---|
| Ciru CROWN DFlash2 | [0.027940](../../loom/20261219T035512.597540Z/kld/scores.json) | 167.14 (162.61–178.31) | 159.64 (155.50–169.79) | 8/8 | 0 / 0 | [1](../../loom/20261218T232925.524493Z/waves/scores.jsonl) · [2](../../loom/20261219T004806.984872Z/waves/scores.jsonl) · [3](../../loom/20261219T015653.860763Z/waves/scores.jsonl) |
| CiruHalo Ultra MTP | [0.026015](../../loom/20261219T031152.837549Z/kld/scores.json) | 165.58 (164.89–166.16) | 158.55 (157.94–159.25) | 8/8 | 0 / 0 | [1](../../loom/20261218T233551.864205Z/waves/scores.jsonl) · [2](../../loom/20261219T004128.024301Z/waves/scores.jsonl) · [3](../../loom/20261219T020306.486473Z/waves/scores.jsonl) |
| Gufo Q8_0 DFlash2 | [0.025312](../../gufo/20261219T030829.791211Z/kld/scores.json) | 163.62 (163.50–165.08) | 158.18 (158.01–159.69) | 8/8 | 0 / 0 | [1](../../gufo/20261218T232736.438187Z/waves/scores.jsonl) · [2](../../gufo/20261219T005010.778398Z/waves/scores.jsonl) · [3](../../gufo/20261219T015507.147852Z/waves/scores.jsonl) |
| Ciru CROWN MTP | [0.027940](../../loom/20261219T035512.597540Z/kld/scores.json) | 162.96 (161.87–165.78) | 155.89 (154.92–158.33) | 8/8 | 0 / 0 | [1](../../loom/20261218T233145.205872Z/waves/scores.jsonl) · [2](../../loom/20261219T004552.297151Z/waves/scores.jsonl) · [3](../../loom/20261219T015859.826418Z/waves/scores.jsonl) |
| Gufo UD-Q8_K_XL DFlash2 | [0.025337](../../gufo/20261219T030946.790181Z/kld/scores.json) | 144.45 (144.41–145.11) | 140.22 (140.18–140.84) | 8/8 | 0 / 0 | [1](../../gufo/20261218T233350.145078Z/waves/scores.jsonl) · [2](../../gufo/20261219T004349.312211Z/waves/scores.jsonl) · [3](../../gufo/20261219T020103.964528Z/waves/scores.jsonl) |

## Original short chat

Rates show the median and range in tokens/s. Overlap is the lowest peak across three C8 waves. Hits and missing counts cover 24 requests.

| Profile | KL v2 | Decode | End-to-end | Overlap | Hits / unknown | Runs |
|---|---:|---:|---:|---:|---:|---|
| Gufo Q8_0 DFlash2 | [0.025312](../../gufo/20261219T030829.791211Z/kld/scores.json) | 147.92 (147.29–148.11) | 143.58 (142.94–143.74) | 8/8 | 0 / 0 | [1](../../gufo/20261219T002513.932350Z/waves/scores.jsonl) · [2](../../gufo/20261219T015305.725388Z/waves/scores.jsonl) · [3](../../gufo/20261219T025210.398850Z/waves/scores.jsonl) |
| Ciru CROWN MTP | [0.027940](../../loom/20261219T035512.597540Z/kld/scores.json) | 135.24 (134.23–144.33) | 129.00 (127.98–138.07) | 8/8 | 0 / 0 | [1](../../loom/20261219T003048.991141Z/waves/scores.jsonl) · [2](../../loom/20261219T014614.691526Z/waves/scores.jsonl) · [3](../../loom/20261219T025750.158455Z/waves/scores.jsonl) |
| Gufo UD-Q8_K_XL DFlash2 | [0.025337](../../gufo/20261219T030946.790181Z/kld/scores.json) | 131.56 (130.71–133.58) | 127.94 (127.11–129.83) | 8/8 | 0 / 0 | [1](../../gufo/20261219T003358.425684Z/waves/scores.jsonl) · [2](../../gufo/20261219T014402.615308Z/waves/scores.jsonl) · [3](../../gufo/20261219T030102.842604Z/waves/scores.jsonl) |
| Ciru CROWN DFlash2 | [0.027940](../../loom/20261219T035512.597540Z/kld/scores.json) | 123.93 (122.11–127.65) | 119.68 (117.64–123.26) | 8/8 | 0 / 0 | [1](../../loom/20261219T002714.732878Z/waves/scores.jsonl) · [2](../../loom/20261219T014934.334467Z/waves/scores.jsonl) · [3](../../loom/20261219T025411.318165Z/waves/scores.jsonl) |
| CiruHalo Ultra MTP | [0.026015](../../loom/20261219T031152.837549Z/kld/scores.json) | 75.06 (74.74–75.29) | 73.75 (73.44–73.97) | 1/8 | 0 / 0 | [1](../../loom/20261219T003611.019081Z/waves/scores.jsonl) · [2](../../loom/20261219T013842.208703Z/waves/scores.jsonl) · [3](../../loom/20261219T030314.806664Z/waves/scores.jsonl) |
