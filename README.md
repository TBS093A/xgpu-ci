# xgpu-ci

This repository is the single source of the CI scripts that every xgpu repository runs:

| Script | What it does |
|---|---|
| `ci-gate.py` | Turns a scanner report or exit code into a pass or fail for one gate, and appends it to `gate-results.json`. Gates include Semgrep, Trivy, coverage and the CI policy (SHA-pinned actions, a top-level `permissions:` block, no `pull_request_target`). Missing or unreadable reports fail. |
| `build-pr-comment.py` | Renders `gate-results.json` as the summary table and the sticky PR comment. The rows come from the repository's `.github/ci-gates.json`. |
| `ci-shared.py` | Checks that a repository's copies of these three scripts equal this repository at one commit, and updates them. |
| `changelog.py` | Deterministically generates Keep-a-Changelog `CHANGELOG.md` files from semver git tags and Conventional Commits. |

### Reusable Workflows (`.github/workflows/reusable-*.yml`)

Consuming repositories can call these SHA-pinned reusable workflows instead of duplicating boilerplate jobs:
- `reusable-ci-policy.yml`: workflow trust-boundary audit + `ci-shared.py verify`
- `reusable-secrets.yml`: pinned Gitleaks scan on `git archive HEAD`
- `reusable-sca-trivy.yml`: pinned Trivy filesystem SCA scan
- `reusable-gate-verdict.yml`: merges `gate-*` artifacts, posts sticky PR table, enforces verdict

Canonical repository templates live in `templates/` (`SECURITY.md`, `CODEOWNERS`, `dependabot.yml`, `PULL_REQUEST_TEMPLATE.md`).

The scripts are used by:

- xgpu-backend
- xgpu-frontend
- xgpu-agent
- xgpu-desktop
- xgpu-helm-charts
- xgpu-plugin-infra
- xgpu-plugin-harness
- xgpu-plugin-artex

## How a repository uses them

Each repository keeps a copy of the three scripts at its root, so every CI job can call `python3 ci-gate.py ...` without fetching anything. Two files say where those copies come from and what the repository reports.

`.github/ci-shared.lock` names the commit of this repository the copies come from:

```json
{"source": "TBS093A/xgpu-ci", "ref": "<40-char commit>", "files": {"ci-gate.py": "<sha256>", "...": "..."}}
```

`.github/ci-gates.json` lists the rows of the repository's table:

```json
{
  "gates":    [["secrets", "Secret scan (gitleaks)"], ["unit-tests", "Tests"]],
  "delivery": [["push", "Push image"], ["tag", "Release tag"]],
  "optional": ["lint"]
}
```

A row listed in `optional` is shown only when its job recorded a result. Any other row that is missing makes the gate "incomplete".

The `ci-policy` job of each repository runs `python3 ci-shared.py verify`, which fails in two cases:

- **A copy was edited in place.** Its sha256 no longer matches the lock.
- **The lock was edited to hide such a change.** The lock no longer matches this repository at `ref`, which `verify` fetches from `raw.githubusercontent.com`.

## Changing a script

1. Open a PR here with a test for the change, then merge it into `main`.
2. In each repository, run this from the repository root:

   ```bash
   python3 ci-shared.py update <new commit of xgpu-ci>
   ```

   It rewrites the three scripts and the lock. Commit them in that repository's PR (`chore(ci): xgpu-ci <short sha>`).

A repository that has not run `update` keeps working on the commit it pins. Moving to a new commit is a choice made in a reviewed PR, the same rule as for SHA-pinned actions.

Changing `ci-gates.json` needs no change here: it belongs to the repository.

## Tests

```bash
python3 -m unittest discover -s tests -t tests -v
```

CI runs them on Python 3.11, the oldest version a consuming repository uses. It also applies `ci-gate.py ci-policy` to this repository's own workflows.
