# AGENTS.md

Project instructions for coding agents working on kibana-py. This file holds only what is
specific to this repository. General working methodology comes from each agent's own
user-level configuration. Human contributors should start with
[CONTRIBUTING.md](CONTRIBUTING.md); this file links into it rather than repeating it.

## Roles

- **Maintainer (Pedro, `@pedro-angel`)** makes every decision. He pushes release tags and
  changes repository settings, the `main` ruleset, and the cloud environment. GitHub deletes
  a PR's head branch automatically when the PR merges, so nobody deletes merged branches by
  hand.
- **The owner agent** (currently Claude) drives the project day to day: it fixes, opens and
  merges its own PRs under the rules below, prepares releases up to the tag, handles
  Dependabot PRs, reads the daily `Dependency audit` and weekly `Basic license` workflow runs (a
  failed or disabled run is an open item), and keeps the future-work backlog current. It asks the maintainer when a
  decision is his, and otherwise acts.

## The future-work backlog

The backlog is the "Future work" tab of a Claude Docs document in the maintainer's Claude
account: <https://claude.ai/artifact/21UsYCAf4BCGgbky3mW9Uk>. Agents outside that account
cannot open it; ask the maintainer instead.

- Only the owner project's main chat edits it. Threads and scheduled tasks report new
  ideas, status changes and landed items to the main chat, which updates the tab.
- It holds **future work only**, and it is kept current: an item leaves the list in the same
  turn it lands, and changes in the same turn its status changes (decided, started,
  blocked). Git history and `CHANGELOG.md` record what was done.
- Each item names an owner. The agent does the items it owns whenever nothing else is open.
- Answer a comment addressed to the agent in its own thread.

## Before you merge

1. **CI is green** on the PR head. `.github/workflows/ci.yml` holds every CI job, including
   the review of step 4, and its `ci` job passes only when every other job in it succeeded.
   The `main` ruleset requires `ci` alone, and requires the branch to be up to date with
   `main`.
2. **The Definition-of-Done gate says GO** on a clean checkout of the PR head:
   `make dod` (criteria in `dod.config`, script in `scripts/checks/definition-of-done.sh`).
   - Verdicts are `GO`, `NO-GO` and `BLOCKED` (exit 3). `BLOCKED` means the host cannot run
     a criterion; it is never a pass.
   - `unit_green` and `matrix_green` can be certified by CI when the host blocks them (a
     missing capability such as IPv6, or a missing Python interpreter): the gate accepts a
     success with 0 skips from every `Unit/Lint/Type Python <v>` job at the same, clean
     commit (the per-version jobs, not the `Unit/Lint/Type` fan-in). `integration_green` and `benchmark_green` have no CI substitute; they need
     Docker and the local stack on the host.
   - Start the gate after the PR's CI has finished. Before that, a criterion the host blocks
     (`unit_green` or `matrix_green`) cannot be certified by CI yet and stays `BLOCKED`;
     rerunning only those criteria at the same commit
     (`scripts/checks/definition-of-done.sh <config with only them required>`) is enough,
     and you say so in the verdict.
   - The full gate takes about 35 minutes with the local stack up, longer than a cloud
     session's default 30-minute limit for a background command; give it a longer timeout.
     A run that dies on a time limit has no verdict; rerun it.
   - Never report or merge on a partial or faked GO. If a step fails, find out why. A timing
     flake counts only after it passes on rerun with no code change, and you say so.
3. **Post the verdict on the PR** as a comment: each criterion's result, test counts, and
   anything unusual (a rerun, a skip and why).
4. **The independent review has no 🔴 findings.** The `PR review` job of `ci.yml` runs the
   read-only reviewer as `main` defines it (`.claude/agents/pr-reviewer.md`, `REVIEW.md` and
   this file, read from a checkout of `main`, never from the PR) on every pull request at each
   push and when it is marked ready, and the `PR review verdict` job keeps its report in one PR
   comment and fails on a 🔴. Both are part of `ci`, so the review at the PR head is required.
   Fix every 🔴; fix or answer each 🟡; send each 🟣 to the backlog. Put the findings and what
   you did about them in the verdict comment.
   - The review job holds the maintainer's Claude subscription token and runs no code from the
     PR: it reads the head as files, with read-only tools. It fails, and so does `ci`, when the
     token is missing (a Dependabot PR needs it in the Dependabot secrets too) and on a PR from
     a fork. Fork commits are read, then taken onto a branch of this repository and reviewed
     there.
   - On a draft both review jobs are skipped and `ci` accepts the skip; marking the PR ready
     runs the full review, which `ci` then requires. So before merging, check that the review
     comment exists and names the PR head's short SHA with `Verdict: CLEAR` (for a PR that
     changes the review's parts of `ci.yml`, the subagent review below counts instead).
   - The review's parts of `.github/workflows/ci.yml` are everything in it except the entries
     of the other jobs under `jobs:`: the workflow-level keys (`on`, `env`, `defaults`,
     `permissions`, `concurrency`), the `review` and `review-report` jobs, and the `ci` job. A
     workflow-level `env`, for example, reaches the review job. A PR runs its own copy of `ci.yml`, so a PR that changes any of them judges itself with the
     changed copy. Its own report does not count: run the reviewer as `main` defines it, as a
     fresh subagent whose instructions are
     `git show origin/main:.claude/agents/pr-reviewer.md`, given only the PR number, and put
     its findings in the verdict comment. Review again if later commits change more than the
     findings asked for.
   - A PR that changes the review rules (`REVIEW.md`, this file's merge gate,
     `.claude/agents/pr-reviewer.md`, or the review's parts of `ci.yml` above) needs the
     maintainer's explicit approval of that change before it merges.

Merge discipline:

- Merge **one PR at a time** with a merge commit, then wait for `main`'s CI on that merge
  commit before merging the next. `ci.yml` and `docs.yml` never cancel runs
  on `main`, so every merge commit keeps a complete CI result.
- Never rewrite history on someone else's branch, never skip or disable a test to get
  green, and never push an empty commit to re-trigger CI.

## Changes

- Commit subjects use conventional-commit style (`feat:`, `fix:`, `docs:`, `ci(checks):`,
  `chore:`); the body says why. Every commit carries a provenance trailer
  (`Signed-off-by:`, `Co-Authored-By:`, `Refs:` or `Evidence:`). The commit-msg hook that
  `make setup` installs checks both, and the `pre-commit` CI job checks every commit a PR
  adds; see [CONTRIBUTING.md](CONTRIBUTING.md#5-commit-changes).
- `CHANGELOG.md` follows the [Changelog Policy](CONTRIBUTING.md#changelog-policy):
  user-facing and contributor-tool changes get an entry, CI-only plumbing does not,
  release-pipeline behaviour does. Mirror entries in `docs/source/changelog.md`.
- Supported Python versions are listed in `noxfile.py`, `.github/workflows/ci.yml`,
  `.github/workflows/dependency-audit.yml`, the `pyproject.toml` classifiers,
  `docs/source/development/testing.md` and `PUBLISHING_GUIDE.md`; change them together.
  The minimum version is also stated in many places, including `pyproject.toml` (`requires-python`, black and ruff `target-version`,
  mypy `python_version`), the README, the installation docs and the `Makefile`; when raising
  it, find every statement with `git grep -nE '3\.11|py311'` (ignoring the changelogs and
  `docs/evidence/`) and update them all. The `main` ruleset requires only the `ci`
  fan-in job, never a per-version name, so adding or removing a version needs no ruleset
  change. Supported Kibana versions follow
  [version-support.md](docs/source/development/version-support.md).

## Releases

Follow [release-process.md](docs/source/development/release-process.md). Specific to how
this repository is run:

- The agent lands the release PR. The **maintainer pushes the annotated tag**; give him the
  exact command.
- Before giving him that command, confirm with `gh api` that every CI run on `main` has
  completed with success, including each run on the release PR's merge commit. A run that
  is still queued or in progress counts as not green. For the merge commit:
  `gh api "repos/pedro-angel/kibana-py/actions/runs?branch=main&head_sha=$(gh api repos/pedro-angel/kibana-py/commits/main --jq .sha)" --jq '.workflow_runs[] | [.name, .status, .conclusion] | @tsv'`
  must list `CI` and `Documentation`, each `completed` and `success`. It asks
  GitHub for `main`'s SHA, so a stale local `origin/main` cannot point it at an older commit.
- Before giving him that command, run the unit suite at the release commit on a host with
  IPv6 and confirm 0 failed and 0 skipped. Cloud sessions have no IPv6, so the owner agent
  runs it on the maintainer's IPv6 host through a remote session; if it cannot reach one,
  it asks him. Rerun it if anything besides the version bump lands before the tag.
- Pushing the tag runs `release.yml`: validation, build, the integration gate, PyPI, a
  check that the published version installs from PyPI, the GitHub release, then a check
  that Read the Docs built `stable` for that commit.
- After it finishes, the `verify-pypi` job's log confirms which version PyPI installs. To
  confirm the change the release was for, install the new version in a clean environment
  and exercise that change.

## Working in a Claude Code cloud session

The environment is described in
[cloud-environment.md](docs/source/development/cloud-environment.md). Gotchas that have
already cost time:

- **In a Claude Project thread the `SessionStart` hook does not run**, so the session starts
  with no `.venv` and no Docker daemon. Use the `make` targets: each one that needs `.venv`
  builds it on first use (except `make fix`, `make test-integration-ci` and
  `make test-integration-basic`, which use the `PYTEST` you pass), and
  `make stack-start` and `make dod` start `dockerd`. A script you run directly, such as `./scripts/ci-stack-up.sh`, needs `./scripts/docker-up.sh` first.

- **Do not export `elastic-start-local/.env` into your shell** (`set -a; source …` or
  `export $(cat …)`) before running tests. Its empty `ES_LOCAL_API_KEY` then wins over the
  real key in `.env.local`, because `examples/utils.py` loads both with
  `os.environ.setdefault`, and an exported variable is already set. The tests load the
  files themselves.
- A git worktree needs `.venv` symlinked, `elastic-start-local/.env` and `.env.local`
  copied, and `PYTHONPATH=$PWD`. The linked `.venv` must contain `.setup-complete`: run any
  `make` target in the main checkout first, or the worktree's first target tries to rebuild
  it and `python -m venv` fails on the symlink.
- Pushing tags is refused (HTTP 403); the maintainer pushes them.
- GitHub's GraphQL API is refused, so `gh pr …` fails; use `gh api` REST calls.
- Disk is a fixed per-session allowance, so `df` can show free space that you cannot use;
  "no space left on device" means the allowance is spent. Each Kibana or Elasticsearch image
  is about 2.5 GB. Remove the images of an old patch version before pulling a new pin, or
  writes (git included) start failing.
- Network access is a host allowlist. A wildcard such as `*.readthedocs.org` matches
  subdomains only, not the bare domain `readthedocs.org`, which needs its own entry.
