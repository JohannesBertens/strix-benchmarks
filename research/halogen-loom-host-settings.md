# GPU settings for Halogen and Loom on Strix Halo

30 December 2026 · Ryzen AI Max+ 395 · 128 GiB · Fedora 44 · kernel 7.3.9-200.fc44 · gfx1151

## Host state on December 31

The host now boots with `amd_iommu=off`, `ttm.pages_limit=30408704`, 116 GiB GTT and 512 MiB VRAM. The deprecated `amdgpu.gttsize` parameter is absent. EPP is `balance_performance`. kdump and rasdaemon were active, with a 512 MiB crash kernel reservation. The earlier recommendation below predates the final selection. The measured comparison is at the end of this note. With the driver disabled, the IOMMU group paths in the diagnostic commands may be absent.

## Original recommendation

Keep the normal translated default for everyday use. **Under that policy the Radeon GPU already uses an identity domain.** Global passthrough would change the default for other devices. Global passthrough remains untested locally. The local comparison below covers disabling the IOMMU.

| Policy | Effect | Implication here |
|---|---|---|
| Normal translated default | Linux selects translated DMA for most groups. Interrupt remapping is active. | GPU group 20 and XDNA group 26 already report `identity`. The other 30 groups report DMA or DMA-FQ. |
| `iommu=pt` or `iommu.passthrough=1` | Select identity mapping by default for eligible devices while keeping the IOMMU subsystem active. | Reduces DMA isolation for additional devices. The GPU already has this mapping. Device assignment to a VM is a separate operation. |
| `amd_iommu=off` | Disable the AMD IOMMU driver across the host. | Gives up AMD IOMMU isolation and interrupt remapping. Avoid when relying on VFIO, untrusted DMA devices or the NPU. |

Verify each boot using the device path because group numbers can change. Identity describes the DMA domain. The GPU still uses its own virtual memory system. See [Linux IOMMU group types](https://github.com/torvalds/linux/blob/master/Documentation/ABI/testing/sysfs-kernel-iommu_groups) and [kernel parameters](https://docs.kernel.org/admin-guide/kernel-parameters.html).

```bash
cat /proc/cmdline
cat /sys/class/drm/card*/device/iommu_group/type
cat /sys/kernel/iommu_groups/*/type | sort | uniq -c
cat /sys/module/ttm/parameters/pages_limit
cat /sys/class/drm/card*/device/mem_info_gtt_total
journalctl -k -b -g 'Default domain type|Interrupt remapping|GTT memory ready'
```

## Evidence on speed

[Halogen's reference measurements](https://github.com/peonist-ai/halogen-flash-server/blob/main/docs/performance.md#earlier-releases-on-the-reference-machine) compare off and passthrough on one Max+ 395. A 2,048-token prefill ran at 460 tok/s off and 385 tok/s in passthrough. That is a 16.3% loss relative to off or a 19.5% increase relative to passthrough. The authors saw higher SoC power and lower shader clocks with passthrough. Bandwidth-limited measurements were unchanged. They did not test the translated default. These figures do not predict our Qwen4 speed. Their [host configuration](https://github.com/peonist-ai/halogen-flash-server/blob/main/docs/troubleshooting.md) includes other changes they did not individually test.

I found no controlled Loom IOMMU comparison. A [separate Strix Halo test](https://github.com/lhl/strix-halo-testing/blob/main/llm-bench/README.md) found smaller effects in llama.cpp than in a memory benchmark. A faster synthetic memory read cannot establish a Loom speedup.

## Memory and power

The pre-test limit was `ttm.pages_limit=28311552` (108 GiB with 4 KiB pages). Both test boots used 116 GiB. Leave deprecated `amdgpu.gttsize` unset. A higher mapping ceiling can help when it changes offload, cache size, or admission. A model already resident with the same execution plan has no demonstrated speed gain from raising the ceiling. The old 124 GiB request was clamped to 120,368 MiB. The limit cannot reserve free RAM for Linux. Monitor MemAvailable and swap traffic as well as GTT. See [AMD on unified memory](https://rocm.docs.amd.com/en/latest/reference/system-optimization/rdna3-5.html) and [AMDGPU parameters](https://docs.kernel.org/gpu/amdgpu/module-parameters.html).

The initial BIOS configuration reserved 8 GiB. If large models are essential, try the smallest supported UMA reservation compatible with the display before raising the mapping limit. A 112 GiB trial uses 29,360,128 pages. First reduce context and slots. Keep kdump and rasdaemon enabled. Hold the current amd-pstate active EPP setting of balance_performance fixed for comparisons. Log package power, clocks and temperature. See [AMD P-State](https://docs.kernel.org/admin-guide/pm/amd-pstate.html).

## Engine choices from saved runs

The historical numbers below were collected before the recent boot changes. They compare entire configurations, including different weights. Rates are single-request decode and prefill in tok/s.

| Workload | Starting configuration | Decode / prefill | Practical choice |
|---|---|---:|---|
| [Qwen4 Halogen](../results/reference/20261221T104400Z/report.md) | 0.23.11 HT4 MTP, HALOGEN_DF2_FILE=none | 134.7 / 4,151 | MTP reached 255.1 end-to-end tok/s with 16/16 overlap. Start with one slot for interactive use. Mixed led narrowly on matched short C8, MTP led on long C8. |
| [Qwen4 Loom](../results/reference/20261217T200401Z/report.md) | 0.3.0 Ciru Super DFlash2, vision-dflash-1m-c8 | 132.5 / 3,919 | For closer agreement with BF16 use UD-Q4_K_XL DFlash2 at 118.4 / 4,155. Mean KL was 0.041402 vs 0.079826 nats on the corresponding AR targets. |
| [Qwen3.8 Flash-Next](../results/qwen3.8-flash-next/speed.json) | Halogen 0.24.2 HT43, R2 HT4 draft head | 82.18 / 2,063 | Retain the separate n-gram table and pinned [profile](../scripts/flash-next/README.md). |
| [NemoChonk](../results/reference/20261223T160326Z/overview.md) | Loom UD-Q4_K_XL MTP | 70.1 / 2,850 | Fastest of the three Loom packs in this comparison. |
| [Muse-Glimmer](../results/muse-glimmer-1.5/dashboard-20261223.json) | libosmos INT4-Q4_K DFlash2 | 106.1 / 534 | Loom DFlash2 had faster prefill at 664 tok/s and lower mean KL. |
| [Mistral 5 Flash](../results/mistral-5-flash/speed.json) | Loom MASTERCLASS MTP-3 | 25.37 / 458 | [MASTERCLASS](../results/mistral-5-flash/masterclass/20261226T162233.635529Z/run.json) peaked at 104.24 GiB GTT. [CROWN](../results/mistral-5-flash/crown/20261226T170708.423838Z/run.json) peaked at 108.58 GiB with 0.51 GiB available. Recheck fit before a full run. |
| [Hy4.1 Flash](../results/hy41/speed.json) | WarpGrid FITQ 2.0, 3.05 bpw | 49.62 / 886 | Historical peak GTT 94.11 GiB. |
| [DeepSeek V4.1 Flash](../research/alternative-speed-20261228.md) | HTR 1.55 bpw DSpark-5 | 42.97 / 688 | [HTR](../results/deepseek-1214/htr-155/20261227T213745.670016Z/run.json) peaked at 107.48 GiB with 1.02 GiB available. Loom target-only reached 24.92 / 836. Start at C1. |

For shared prompts compare cold and warm runs separately. [Local trials](../results/reference/20261217T200401Z/trials.md) showed Loom reuse at 16K and 64K. Halogen recorded no hits with that cache configuration. Use the agent profile for repeated conversations. Keep the [Loom launcher](../scripts/loom/start.sh) elastic baseline for reproduction. Test fixed backing separately with a preset that fits. [ROCm issue 3347](https://github.com/ROCm/hrx-system/issues/3347) concerns 0.2.0 and cannot establish the best backing for 0.3.0. On [llama.cpp HIP](../scripts/llama.cpp/start.sh), keep full offload and flash attention and compare microbatches 512, 2048 and 4096 at a fixed 4096 batch.

## Controlled comparison

1. Keep the kernel, BIOS, TTM, package power, EPP, engine builds, weights and cache settings fixed. Record the boot ID and group types. Verify GPU idle and port 18088 free. Leave Halogen autostart off.
2. Run Halogen HT4 MTP and Loom Ciru Super DFlash2 separately. Use identical 4K prose and code fixtures, then 32K and 128K if stable. Require 128 tokens and zero cached input. Use three cold launches per configuration.
3. Compare current default and off only if the DMA tradeoff is acceptable. Add global passthrough as a third arm if needed. Repeat the baseline after the changed boot to check drift.
4. Compare median and range for prefill, first text and decode separately. Record GTT, available RAM, swap activity, clocks, package power and temperature. Check C1 and C8 with measured overlap. Stop on GPU scheduler errors or hardware faults. Retain the current policy if gains are within run variability.

## Local Halogen comparison after the BIOS changes

On 30 December the UMA reservation was reduced to 512 MiB and GTT verified at 116 GiB. The first boot used the translated default with the GPU in its own identity domain. The second boot added only `amd_iommu=off` to the same kernel command line. Both used the higher-power BIOS configuration. Linux could not read the firmware power limits directly.

| Qwen4 HT4 MTP, Halogen 0.23.11 | [Default](../results/halogen/20261230T095713.466786Z/speed/summary.json) | [Off](../results/halogen/20261230T100813.269665Z/speed/summary.json) | Change |
|---|---:|---:|---:|
| Decode, tokens/s | 125.25 | 128.74 | +2.78% |
| Prefill, tokens/s | 3,980.20 | 4,062.41 | +2.07% |
| Median active package power, W | 139.7 | 139.9 | +0.2 |
| Median active GPU clock, MHz | 2,793 | 2,794 | +1 |

Each boot covered three fresh launches of six single-client prompts with 128 output tokens and no reported cache reuse. Rates are medians of the six prompt medians. Active telemetry includes samples above 1,800 MHz GPU clock. All 18 paired texts and draft counts matched. All six prompt medians improved on both metrics, though all six decode ranges and three prefill ranges overlapped. This was one boot per policy. Retain the normal boot default for everyday use. A repeat with reversed boot order would help distinguish these small changes from variation between boots. Loom remains untested in this comparison.
