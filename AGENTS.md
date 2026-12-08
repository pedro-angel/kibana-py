# AGENTS.md

Project instructions for coding agents working on kibana-py. This file holds only what is
specific to this repository. General working methodology comes from each agent's own
user-level configuration. Human contributors should start with
[CONTRIBUTING.md](CONTRIBUTING.md); this file links into it rather than repeating it.

## Roles

- **Maintainer (Pedro, `@pedro-angel`)** makes every decision. He pushes release tags,
  deletes branches by hand (there is no automatic branch deletion), and changes repository
  settings, the `main` ruleset, and the cloud environment.
- **The owner agent** (currently Claude) drives the project day to day: it fixes, opens and
  merges its own PRs under the rules below, prepares releases up to the tag, handles
  Dependabot PRs, and keeps the future-work backlog current. It asks the maintainer when a
  decision is his, and otherwise acts.

## The future-work backlog

The backlog lives in a Claude Docs document in the maintainer's Claude account:
<https://claude.ai/artifact/Jb96zmCcskhaUDKYaQPbUJ>. Agents outside that account cannot
open it; ask the maintainer instead.

- It holds **future work only**. Remove an item in the same change that lands it; git
  history and `CHANGELOG.md` record what was done.
- Update it in the same turn as any status change (decided, started, blocked, landed).
- Each item names an owner. The agent does the items it owns whenever nothing else is open.
- Answer a comment addressed to the agent in its own thread.

## Before you merge

1. **CI is green** on the PR head. The `main` ruleset requires `pre-commit`,
   `supported-versions` and `Unit/Lint/Type Python <v>` for every supported version, and
   requires the branch to be up to date with `main`.
2. **The Definition-of-Done gate says GO** on a clean checkout of the PR head:
   `make dod` (criteria in `dod.config`, script in `scripts/checks/definition-of-done.sh`).
   - Verdicts are `GO`, `NO-GO` and `BLOCKED` (exit 3). `BLOCKED` means the host cannot run
     a criterion; it is never a pass.
   - `unit_green` on a host without a capability (for example no IPv6) is certified by CI:
     the gate accepts a `Unit/Lint/Type` success with 0 skips on every supported Python at
     the same commit.
   - The full gate takes about 35 minutes with the local stack up. A run that dies on a
     time limit has no verdict; rerun it.
   - Never report or merge on a partial or faked GO. If a step fails, find out why. A timing
     flake counts only after it passes on rerun with no code change, and you say so.
3. **Post the verdict on the PR** as a comment: each criterion's result, test counts, and
   anything unusual (a rerun, a skip and why).
4. **The independent review has no open blocking findings**, once one is configured.

Merge discipline:

- Merge **one PR at a time** with a merge commit, then wait for `main`'s CI on that merge
  commit before merging the next. `checks.yml`, `test.yml` and `docs.yml` never cancel runs
  on `main`, so every merge commit keeps a complete CI result.
- Never rewrite history on someone else's branch, never skip or disable a test to get
  green, and never push an empty commit to re-trigger CI.

## Changes

- Commit subjects use conventional-commit style (`feat:`, `fix:`, `docs:`, `ci(checks):`,
  `chore:`); the body says why.
- `CHANGELOG.md` follows the [Changelog Policy](CONTRIBUTING.md#changelog-policy):
  user-facing and contributor-tool changes get an entry, CI-only plumbing does not,
  release-pipeline behaviour does. Mirror entries in `docs/source/changelog.md`.
- Supported Python versions are listed in `noxfile.py`, `.github/workflows/test.yml`,
  the `pyproject.toml` classifiers and `docs/source/development/testing.md`; change them
  together. Supported Kibana versions follow
  [version-support.md](docs/source/development/version-support.md).

## Releases

Follow [release-process.md](docs/source/development/release-process.md). Specific to how
this repository is run:

- The agent lands the release PR. The **maintainer pushes the annotated tag**; give him the
  exact command.
- Pushing the tag runs `release.yml`: validation, build, the integration gate, PyPI,
  the GitHub release, then a check that Read the Docs built `stable` for that commit.
- After it finishes, install the new version from PyPI in a clean environment and confirm
  the change the release was for.

## Working in a Claude Code cloud session

The environment is described in
[cloud-environment.md](docs/source/development/cloud-environment.md). Gotchas that have
already cost time:

- **Do not `source elastic-start-local/.env` before running tests.** Its empty
  `ES_LOCAL_API_KEY` wins over the real key in `.env.local`, because
  `examples/utils.py` loads both with `os.environ.setdefault`. The tests load the files
  themselves.
- A git worktree needs `.venv` symlinked, `elastic-start-local/.env` and `.env.local`
  copied, and `PYTHONPATH=$PWD`.
- Pushing tags is refused (HTTP 403); the maintainer pushes them.
- GitHub's GraphQL API is refused, so `gh pr …` fails; use `gh api` REST calls.
- Network access is an exact-host allowlist. A wildcard such as `*.readthedocs.org` does
  not match the bare domain `readthedocs.org`.
