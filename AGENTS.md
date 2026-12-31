# Strix benchmarks

Compare local inference on AMD Strix Halo (gfx1151) with fixed inputs. Qwen4-35B-A3B is the default. Other models have their own launchers, token counts, evidence paths and references. Keep GPU-only profiles separate from other hardware.

## Start a session
1. Read [README.md](README.md), [CONTRIBUTING.md](CONTRIBUTING.md) and the model guide linked from the README. Review [OPTIMIZATION.md](OPTIMIZATION.md) before scheduling tests.
2. Run `git status -sb`. Preserve existing edits, local experiments and failed runs. On the benchmark host, read the ignored `MINI-BACKUP.local.md` for the handoff, device checks, storage and pending work. Keep it and `.env` private.
3. Check live jobs, free disk space, port 18088, GPU clients and available memory. Recheck before each real phase. A free port alone does not establish that the GPU is idle. Never stop production services or reserve a live GPU without authorization.
4. Preview the exact launcher with `--plan` where supported. Match the build, model revision, weights, quantization, draft mode, KV and slots to the intended comparison. Launcher defaults may predate the dashboard.

## Measurements and evidence
- `scripts/common/benchmark.py` owns the shared lifecycle and `scripts/common/env.sh` supplies shell defaults. See [checkpoint runs](scripts/halogen/CHECKPOINTS.md) for recent version overrides. Skip [paused Engine Lab](scripts/strix-lab/README.md) and [archived MBufo](scripts/mbufo/README.md) in scheduled runs.
- Disable prefix caching, retained sessions and replay for cold speed and independent concurrency comparisons. Verify zero reuse per request. Missing counters are unknown. Keep intentional reuse, agent and vision probes separate.
- Keep fixtures, tokenizers, checksums and teachers in `data/` fixed. Report actual overlap at each offered load and matched KLD positions. Compare draft output against same-build AR on the same pack. A shared target KLD score does not establish greedy parity.
- Keep `results/<engine>/<UTC>/` for Qwen4 and `results/<model>/<profile>/<UTC>/` for model-specific runs. Inspect `run.json` and phase evidence. Preserve failed attempts and retry only the failed phase in a new directory. Never hand-edit measurements.
- Keep weights outside Git and builds under `.cache/`. Retain local binaries, dumps and launch logs outside the published evidence. Sanitize private metadata before publishing. Archive cold assets with checksum verification before releasing local copies.

## Publication
- A PR may change one engine’s startup parameters OR one benchmark behavior. Never include results in a PR. Stage explicit paths. `python3 .github/pr_scope.py origin/main` checks committed PR paths.
- Maintainers publish evidence separately. Follow the [dashboard workflow](README.md#dashboard-updates). Check the site's pinned manifest against completed captures before publishing. Exclude short screens, failed attempts and incomplete series.
- **Always fold new results into the existing model or Quality view.** Update the corresponding rows, charts, filters, run details and source links together. Never add a separate release table, heading or tab for a refresh. Supersede older builds of the same configuration while keeping distinct packs and modes and preserving historical evidence.
- Fill missing metrics only from matching captures. Use `na` for unavailable measurements and `OOM` only for confirmed memory failures. Keep incomplete quality captures off the Quality view.
- Publish the benchmark evidence first, then pin the dashboard to that commit. Check the deployed view for duplicate rows, chart placement and working evidence links.

## Checks from the repository root
- `.venv/bin/python scripts/common/verify.py` checks inputs, launch plans and the BF16 repeat on CPU.
- `MODE=ar scripts/gufo/benchmark.sh all --plan` previews launches without starting a server.
- `.venv/bin/python scripts/common/smoke.py` uses a simulated endpoint on port 18088. Run only when idle.
