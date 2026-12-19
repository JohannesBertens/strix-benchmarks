# Time spent on the extended run

From 2026-12-18T13:57:43 to 2026-12-19T19:49:37 UTC, the queue covered 186 phase attempts in **29:51:55**. The [launch ledger](schedule.json) records start and finish times, run directories and the local raw and scored artifact completion times. This starts with the first additional concurrency launch. Earlier evidence reused by the reports and work after the final benchmark are outside the interval.

Read the first two tables as separate views of the same wall time. The remaining tables break down specific subsets. Shares use the subtotal of each table. Excluded attempts include failed runs and the short Brane capture. Successful retries count under their final phase.

Time to first text includes queuing, prefill and initial generation. During concurrent generation, some requests may still be processing prompts. Each batch counts once from the earliest request through the latest text. Residual time includes model load, readiness checks, teardown, input preparation and client bookkeeping. The KL timing split uses raw and score file completion times. These estimates cannot separate GPU kernels from host work.

## By phase

| Item | h:mm:ss | Share |
|---|---:|---:|
| speed | 13:39:57 | 45.8% |
| kld | 4:06:07 | 13.7% |
| additional waves | 3:39:23 | 12.2% |
| repeat waves | 3:30:53 | 11.8% |
| scale8 | 1:49:48 | 6.1% |
| scale1 | 1:10:00 | 3.9% |
| discarded | 0:38:10 | 2.1% |
| soak | 0:28:48 | 1.6% |
| reuse64 | 0:27:03 | 1.5% |
| reuse | 0:09:34 | 0.5% |
| Between launches | 0:08:10 | 0.5% |
| coding | 0:04:00 | 0.2% |

## By activity

| Item | h:mm:ss | Share |
|---|---:|---:|
| Single-request time to first text | 11:37:45 | 38.9% |
| Wave and trial first-to-last text span | 6:55:36 | 23.2% |
| KL setup, capture, export and teardown | 4:05:36 | 13.7% |
| Wave and trial time to earliest text | 2:59:30 | 10.0% |
| Startup, shutdown and other client overhead | 2:42:22 | 9.1% |
| Excluded attempts | 0:38:10 | 2.1% |
| Single-request generation after first text | 0:35:50 | 2.0% |
| Warm-up | 0:08:24 | 0.5% |
| Between launches | 0:08:10 | 0.5% |
| KL verification and scoring after raw output | 0:00:31 | 0.0% |

## Single-request speed by engine including setup

| Item | h:mm:ss | Share |
|---|---:|---:|
| llama.cpp | 7:46:57 | 56.9% |
| loom | 1:05:45 | 8.0% |
| brane | 0:49:35 | 6.0% |
| abyss | 0:49:34 | 6.0% |
| libstrix | 0:44:30 | 5.4% |
| gfx1151 | 0:35:43 | 4.4% |
| gufo | 0:21:55 | 2.7% |
| strix-qwen4 | 0:17:42 | 2.2% |
| paoai | 0:15:17 | 1.9% |
| libosmos | 0:11:32 | 1.4% |
| strix-llama | 0:10:45 | 1.3% |
| hon6 | 0:09:29 | 1.2% |
| superroc | 0:07:40 | 0.9% |
| snailgufo | 0:07:33 | 0.9% |
| crucible | 0:05:59 | 0.7% |

## Timed single-request prompts without setup

| Item | h:mm:ss | Share |
|---|---:|---:|
| code_128k | 6:20:42 | 51.9% |
| prose_128k | 3:53:22 | 31.8% |
| code_32k | 0:58:38 | 8.0% |
| prose_32k | 0:41:46 | 5.7% |
| code_4k | 0:09:48 | 1.3% |
| prose_4k | 0:09:22 | 1.3% |

## Concurrency launches by workload

| Item | h:mm:ss | Share |
|---|---:|---:|
| 32k | 4:41:40 | 65.5% |
| chat | 1:24:46 | 19.7% |
| control | 1:03:50 | 14.8% |
