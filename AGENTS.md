# Strix benchmarks

Measure Qwen4-35B-A3B speed and next-token divergence on AMD Strix Halo.
Keep inputs fixed so measurements can be reproduced across engine versions.

## Layout
- `scripts/<engine>/start.sh` starts one server. `benchmark.sh` runs the shared driver.
- `scripts/common/benchmark.py` owns lifecycle, phases, validation and output paths.
- `scripts/common/env.sh` supplies shared shell defaults. Historical launchers live in each engine’s `archive/`.
- `data/` holds immutable fixtures, tokenizer, checksums and BF16 references.
- `results/<engine>/<UTC timestamp>/` contains run.json and phase evidence. Never edit measurements by hand.
- Run evidence is visible to Git. Keep binary dumps and launch logs local. Sanitize private metadata before publishing evidence directly.
- `.cache/` holds local builds. Model weights stay outside Git.

## Working rules
- Read [README.md](README.md) for engine prerequisites and [CONTRIBUTING.md](CONTRIBUTING.md) for PR scope.
- A PR may change one engine’s startup parameters OR one benchmark behavior. Never include results in a PR.
- Preserve the original capture on failure. Diagnose from run.json and logs, then retry only the failed phase.
- Never stop production services or reserve a live GPU without authorization. Check port 18088 and GPU availability.
- Skip [paused Engine Lab](scripts/strix-lab/README.md) and archived MBufo in scheduled runs. MBufo’s slowdown above 262,144 tokens is documented in scripts/mbufo/README.md. Report actual concurrency overlap and KLD coverage.

## Check from repository root
- `.venv/bin/python scripts/common/verify.py` checks inputs, launch plans and the BF16 repeat on CPU.
- `MODE=ar scripts/gufo/benchmark.sh all --plan` previews launches without starting a server.
- `.venv/bin/python scripts/common/smoke.py` uses a simulated endpoint on port 18088. Run only when idle.
- `python3 .github/pr_scope.py origin/main` checks committed PR paths. Stage files explicitly.
