# December 20 release screen

The [December 17 shortlist](../../results/reference/20261217T200401Z/report.md) uses three runtimes. Loom stayed at 0.3.0. This screen tests the five newer Halogen images with MTP and the 17 newer Crucible releases with DFlash2, plus fresh 0.23.5 and 0.45.1 controls. The options match the engine launchers. These short runs do not qualify for the three-launch, six-prompt ranking.

Use the [repository prerequisites](../../README.md#quick-start) and model paths. Check the GPU is available and port 18088 is free. From the repository root, preview a launch with `--plan`. Remove that flag to run it. The wrapper downloads pinned artifacts on demand. It checks Crucible archives and the optional mixed drafter by SHA256 and addresses Halogen images by digest. No native KLD build is needed for these phases.

```bash
.venv/bin/python scripts/screen/release.py halogen 0.23.10 mixed --plan
.venv/bin/python scripts/screen/release.py crucible 0.51.2 dflash2 --plan
.venv/bin/python scripts/screen/release.py halogen 0.23.10 mtp --waves --plan
```

For the full set of short tests, run these commands in Bash. Each invocation starts a fresh server through the shared driver. Preserve any failed capture and retry that invocation after diagnosis.

```bash
set -e
screen() { .venv/bin/python scripts/screen/release.py "$@"; }
for patch in {5..10}; do screen halogen "0.23.$patch" mtp; done
for version in 0.45.1 0.46.{0..8} 0.47.0 0.48.{0,1} 0.49.0 0.50.0 0.51.{0..2}; do
  screen crucible "$version" dflash2
done
screen crucible 0.51.2 mtp
screen halogen 0.23.10 ar
screen crucible 0.51.2 ar
screen halogen 0.23.10 mixed
for repeat in 2 3; do
  screen halogen 0.23.10 mtp
  screen halogen 0.23.10 mixed
  screen crucible 0.51.2 dflash2
done
screen halogen 0.23.5 mtp --waves
screen halogen 0.23.10 mtp --waves
screen halogen 0.23.10 mixed --waves
screen crucible 0.51.2 dflash2 --waves
```

The two 4K cases are always prose then code. The optional block drafter uses the [mixed checkpoint](https://huggingface.co/peonist-ai/halogen-qwen4-35b-a3b-ht4/blob/main/qwen4-35b-a3b-dflash2-mixed.hgn). The waves phase sets eight slots and offers two, four and eight clients. Read overlap and cache counters alongside throughput.

To rebuild the published report, run `.venv/bin/python scripts/screen/report.py results/reference/20261220T153745Z`. For a new capture, put the completed run paths relative to `results/` in a JSON array named `runs.json` in a new reference directory. Pass that directory to the report command. The report reads raw speed requests, recomputes wave scores and checks all pinned versions have speed coverage.

## Napkin compatibility check

[Napkin v1.0.0](https://github.com/mavizao/napkin/tree/530364976ec6175e92da2de12d69dfeeeecd5ef1) targets Windows 11 and uses a native engine DLL. Its headline decode rate covers Flash-Next. The separate Qwen4 table uses different prompts, so those rates are excluded here.

For a protocol check, start the upstream simulator in a separate terminal with `python -m napkin serve --simulated --port 18089` from its checkout. From this repository run the following against that simulator only.

```bash
mkdir -p .cache/screen
model=$(curl -fsS http://127.0.0.1:18089/v1/models | .venv/bin/python -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
.venv/bin/python scripts/common/bench-speed.py .cache/screen/napkin-simulation.jsonl --base http://127.0.0.1:18089 --model "$model" --short
```

The simulator accepted streaming completions. Its first measured response reported one cached token and 73 output tokens, so the cold speed check rejected it. This only tests the simulation. Native Qwen4 inference and KL coverage remain unmeasured.
