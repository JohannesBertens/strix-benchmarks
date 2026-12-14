# Contributing to Strix benchmarks

We accept two kinds of pull request. Pick one per PR so reviewers can tell whether a change affects the engine or the measurement.

| Scope | Example | Files to edit |
|---|---|---|
| Startup parameters for **one engine** | Adjust Gufo’s session limit, or change a PaoAI launch flag | That engine’s `start.sh` or startup configuration |
| **One benchmark behavior** | Fix a time-to-first-token calculation or validate that a collector returns the requested probabilities | Shared benchmark code and, if needed, the adapter for one engine |

A shared metric fix can affect several engines through the common runner. Explain the effect on each. Split separate engine edits into separate PRs. Keep startup and measurement changes separate even if they concern the same engine.

**Never submit results in a PR.** That includes logs, summaries, replacements, deletions and renamed files under `results/`. If a measurement looks wrong, identify its run directory in an issue and explain how to reproduce the problem. Maintainers run the official benchmarks and publish measurements separately.

Inputs, BF16 master data, archives, build and installation scripts, dependencies, engine upgrades, documentation and CI changes are outside these PR scopes. Discuss those in an issue first. Do not include weights, credentials or private host logs.

## Prepare a branch

Start from an up-to-date checkout. Use a fork if your access permits one, or a feature branch if you have write access. In this example `origin` points to the main repository.

```bash
git fetch origin
git switch -c gufo-session-limit origin/main
```

Set up the environment using [Quick start](README.md#quick-start). Edit the smallest set of files needed. For a startup change, compare the emitted command before and after the edit. For a measurement fix, describe the existing failure and how to verify the corrected behavior.

```bash
MODE=ar scripts/gufo/benchmark.sh all --plan
.venv/bin/python scripts/common/verify.py
git diff --check
```

Replace Gufo and its mode with the affected configuration. For HTTP changes, run `.venv/bin/python scripts/common/smoke.py` when port 18088 is free. The smoke test simulates responses. Label it as a simulation. If you have an idle Strix Halo host, you can run the relevant real phase and describe what you observed in the PR body. Leave generated files on your machine.

## Open the PR

Stage only the files you intended to edit. The scope check compares committed changes with the branch point.

```bash
git add scripts/gufo/start.sh
git diff --cached
git commit -m "Adjust Gufo session limit for concurrency runs"
python3 .github/pr_scope.py origin/main
git diff --name-status origin/main...HEAD
git push -u origin HEAD
gh pr create --base main --web
```

For a fork, fetch the upstream repository and use `upstream/main` in the checks. Push to your fork and select this repository’s `main` as the PR base. Give the PR a specific title and fill in the [template](.github/pull_request_template.md). Include the version, configuration, commands, expected behavior, observed behavior and any checks you could not run. Explain whether past results remain comparable.

The [scope check](.github/pr_scope.py) accepts edits to existing approved files. It closes PRs with disallowed paths, mixed scopes or changes to multiple engine directories. Check the Actions log for the reason, clean up the branch, rerun the local check and reopen the PR. Reviewers inspect the actual diff for scope, reproducibility and unintended changes to measurements. Push follow-up commits to the same branch.

Merging into `main` requires a current branch, a passing **PR scope** status, resolved review threads and an approving review. New commits dismiss stale approvals. Maintainers publish official results directly from a verified run. Force pushes and deletion of `main` are disabled.
