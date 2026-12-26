# Hy4.1-flash FITQ 2.0 on Strix Halo

[WarpGrid v0.12.0](https://github.com/cglab-public/warpgrid/tree/1b43920ff3859fbae6c32d49370a30f593f87ca1) · [CG/lab 3.05 bpw weights](https://huggingface.co/cglab-org/Hy4.1-flash-FITQ2-3.05bpw/tree/767c77fedac6bdad567366017affad228492f202) · [Upstream AMD recipe](https://github.com/cglab-public/warpgrid/blob/v0.12.0/recipes/hy41-flash/fitq2-strix-halo-rocm.sh)

Run from the root with a local SSD, the repository Python environment, curl, Git, Make, hipcc, hipBLAS and hipBLASLt. The checkpoint needs about 84 GiB. The build targets gfx1151. For Fedora HIP 7.1, the build script moves the alignment attribute before the shared-memory qualifier in two NemoChonk declarations and restores the source after compilation. The Hy4.1 kernels are unmodified. Keep the binary digest in run.json.

```bash
scripts/hy41/build.sh
.venv/bin/python scripts/hy41/measure.py --download
.venv/bin/python scripts/hy41/measure.py --plan
.venv/bin/python scripts/hy41/measure.py --short
.venv/bin/python scripts/hy41/measure.py
.venv/bin/python scripts/hy41/export.py FULL_RUN OUTPUT.json
```

The server listens on loopback port 18088 with four 262,144-token slots, FP8 KV, 2,048-token prefill chunks and DFly2.1 draft depth four. The single-client speed suite uses one active request. Four configured slots do not demonstrate four simultaneous requests at full context.

The screen uses two short prompts. The full suite uses three fresh launches, one warm-up per launch and six prompts per launch. The runner strips Qwen formatting and submits the fixed bodies through the chat API at temperature zero. It checks for zero cached tokens and 128 output tokens per measured request. Report actual input counts, time to first streamed text, prefill as input tokens divided by that time, and decode as 127 divided by first-to-last text time. Use the median per prompt and the median of those six medians. Keep KLD separate.

The original screen reported ten cached warm-up tokens. WarpGrid's
`--no-prefix-cache` controls the radix cache. Hy4.1 uses a separate in-place
slot matcher. The build script adds an opt-in early return to that matcher
and restores the checkout after compiling. The speed launcher sets
`STRIX_COLD_PREFILL` to force the existing full-prefill path. The validator
still requires zero reported reuse on every measured request. Tool Eval uses
the same binary with normal slot matching.
