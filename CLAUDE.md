# xgpu-ci

This repository is the source of the CI scripts that the eight xgpu repositories keep copies of. Read `README.md` for how the copies are pinned.

## Rules

1. **Each repository runs these scripts on its own CI, so a change here changes every repository's gate.** Each change comes with a test in `tests/`. A gate stays fail-closed: a missing or unreadable report fails, and a scanner error never counts as clean.
2. **Standard library only, Python 3.11.** The scripts run on bare runners, before any `pip install`.
3. **Nothing repository-specific in the scripts.** Rows, labels and optional gates belong in each repository's `.github/ci-gates.json`. Paths belong in that repository's workflow.
4. **Keep the interface stable.** Existing subcommands, arguments and the `gate-results.json` format are what the workflows of the eight repositories call. Additions are fine. When you remove or rename something, update every consuming repository in the same round of PRs, and name those PRs in this repository's PR.
5. **Rolling out a change.** Merge here first. Then run `python3 ci-shared.py update <commit>` in each repository, each in its own PR. Never edit a vendored copy in place: `ci-shared.py verify` fails on that.

## Commands

```bash
python3 -m unittest discover -s tests -t tests -v
python3 ci-gate.py ci-policy .github/workflows
```
