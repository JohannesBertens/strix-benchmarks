# Qwen4 HT4 MTP verification on 30 December 2026

Halogen 0.23.11 reproduced the December 21 single-client result within 0.3% on both metrics. The dashboard uses the last verification run. The server used one 262,144-token slot, the HT4 target, the v2 MTP head and no prompt cache. Each row summarizes three fresh launches. Each launch followed one warmup with six prose and code requests of 128 output tokens each. The figures are medians of the six prompt medians.

| Host configuration | Decode tok/s | Prefill tok/s | Active package power (W) |
|---|---:|---:|---:|
| [December 21 baseline](../../halogen/20261221T105157.816948Z/speed/summary.json) | 134.66 | 4,151 | 124.9 |
| [Lower power, translated default](../../halogen/20261230T093742.867359Z/speed/summary.json) | 128.33 | 3,673 | 85.1 |
| [Higher power, translated default](../../halogen/20261230T095713.466786Z/speed/summary.json) | 125.25 | 3,980 | 139.7 |
| [Higher power, IOMMU off](../../halogen/20261230T100813.269665Z/speed/summary.json) | 128.74 | 4,062 | 139.9 |
| [Higher power, IOMMU off, reboot verification](../../halogen/20261230T102303.075361Z/speed/summary.json) | 134.54 | 4,140 | 139.8 |

The four December 30 runs used 512 MiB of dedicated VRAM and a 116 GiB GTT limit. The translated default gave the GPU an identity mapping. Active power is median package PPT for telemetry samples with shader clocks above 1,800 MHz. Firmware limits were unavailable. The two IOMMU-off boots differed by 4.5% in decode, more than the first observed advantage of 2.8% over the translated default. These runs cannot establish a precise causal effect.

All 18 outputs in the final run matched the December 21 MTP outputs. The [rebuilt report](ht4.json) also compares the 128 generated tokens for each request against the original greedy AR reference. The [December 21 report](../20261221T104400Z/report.md) documents the unchanged AR and mixed speed runs, the concurrency and agent trials, and target-only KL coverage of 10,240 positions. No concurrency or KL test was repeated for this speed check.

Rebuild the combined report from [the manifest](runs.json) using `.venv/bin/python scripts/common/ht4_report.py results/reference/20261230T102303Z`.
