# Additional single-client speed runs

Use the repository root on Linux gfx1151. See the [common protocol](../../README.md#measuring-speed). These are text-only tests. Use the same raw prompts as the previous Flash-Next runs and the same chat messages as WarpGrid and HTR. Check available memory and storage before downloading. Keep weights on the local SSD and use a separate results directory per configuration.

## Hy4.1 on libosmos

Use libosmos 0.38.5 and its pinned lossless INT4 pack (217 GB). This build uses Fedora ROCm in /usr. The installer verifies the shards, shortlist and DFly2.1 draft weights. Only the run-local settings change to one client, 262,144 context and disabled slot retention.

```bash
mkdir -p .cache/next3
git clone https://github.com/mrsirg97-rgb/libosmos .cache/next3/libosmos
(
  cd .cache/next3/libosmos
  git checkout ae50f259f433c5466e4290ad36b15805247ec34c
  git submodule update --init
  export ROCM=/usr
  make -j10
  make -j8 serve api NPU_LIBS="-no-pie -lamdhip64"
  python3 tools/install/osmos_install.py hy4.1-flash --models "$HOME/models/osmos" --no-build --yes
)
```

## Qwen3.8 Flash-Next on FAF

Use the stock Cheblan pack and Q8 n-gram table (122 GB). Extract the release locally without installing its services. Override the packaged paths to select the stock weights. Disable vision, prompt caching, the separate GPU prefix index and runtime weight edits. Wait at least 65 seconds after the short check before the next launch so the server port can be reused.

```bash
mkdir -p .cache/next3/rpm
(
  cd .cache/next3/rpm
  f=faf-2.3.1-1.x86_64.rpm
  curl -fL "https://github.com/Cheblan/faf/releases/download/2.3.1/$f" -o "$f"
  echo "cd659b064bb3c7e8160c48d2d0566d812477d00e8b18fe82951e72ceb33ecdc9  $f" | sha256sum -c - &&
    rpm2cpio "$f" | cpio -id
)
.venv/bin/python scripts/alternatives/fetch_weights.py faf
```

## DeepSeek V4.1 Flash 1214 on Loom

Allow at least 430 GB for the Mia 1.55 bpw pack, the original Engram shards and the locally regrouped tensors. This uses the single-row text path. The default DSpark-7 launch hit the memory guard even with one row and a smaller context. Use the supported target-only build below. The launcher uses a 118 GB elastic budget, 1,024-token prefill chunks and 196,608 context. It requires at least 107 GiB of available memory. The watchdog stops the server below 2 GiB for four seconds or below 1.5 GiB for two consecutive samples. Keep it active.

```bash
mkdir -p .cache/next3
repo=DeepSeek-V4.1-Flash-1214-Strix-Halo-loom
git clone "https://github.com/halo-box/$repo" ".cache/next3/$repo"
git -C ".cache/next3/$repo" checkout 15c1246d47763fabeed4217196fb4fcf0bf16299
uv python install 3.13
.venv/bin/python scripts/alternatives/fetch_weights.py loom
scripts/alternatives/prepare-loom.sh
```

## Measure and export

Use one profile at a time. Choose `hy-osmos`, `faf` or `ds-loom`. Review the short run before launching the full suite. The first output line is the run directory. Each full capture uses three launches, six cases per launch and 128 requested output tokens. Inspect reported cache use, prompt digests, output lengths and client timing before comparing medians. Generation can include reasoning.

```bash
profile=hy-osmos
.venv/bin/python scripts/alternatives/measure.py "$profile" --plan
.venv/bin/python scripts/alternatives/measure.py "$profile" --short
.venv/bin/python scripts/alternatives/measure.py "$profile"
.venv/bin/python scripts/alternatives/export.py FULL_RUN OUTPUT.json
```

## Replaying the published Flash pages

Run `.venv/bin/python scripts/common/check_flash.py` from the repository root to regenerate the saved single-request exports for Mistral, Qwen3.8, Hy4.1 and DeepSeek into a temporary directory. This compares all ten profiles against the committed JSON without starting any servers. The [Flash Next load and KL protocol](../flash-next/README.md#concurrent-requests) reuses the FAF release and binary checks. DeepSeek also has a [four-row speed follow-up](../htr/README.md#deepseek-concurrent-speed-follow-up). Use the waves argument for the separate Loom package. The default continues to build the single-client baseline.
