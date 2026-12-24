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

The maintainer keeps the backlog privately. Agents that cannot open it ask the maintainer
instead.

- Only the owner project's main chat edits it. Threads and scheduled tasks report new
  ideas, status changes and landed items to the main chat, which updates the backlog.
- It holds **future work only**, and it is kept current: an item leaves the list in the same
  turn it lands, and changes in the same turn its status changes (decided, started,
  blocked). Git history and `CHANGELOG.md` record what was done.
- Each item names an owner. The agent does the items it owns whenever nothing else is open.
- Answer a comment addressed to the agent in its own thread.

## Before you merge

1. **CI is green** on the PR head. `.github/workflows/ci.yml` holds every CI job, including
   `review-gate`, which checks the review of step 4, and its `ci` job passes only when every
   other job in it succeeded.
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
4. **The independent review has no 🔴 findings on the PR head.** It runs outside CI, in a
   session separate from the one that wrote the change, which never reviews its own work.
   - The review session works in a checkout of `main` and exports the PR head as plain files,
     with the diff against `main`, the list of changed files, the commit messages, the branch
     name and the PR title and description. The export writes every tracked file of the head
     through a scratch index (`git read-tree` and `git checkout-index`), never `git archive`,
     whose `export-ignore` in the head's `.gitattributes` could hide files. It runs
     `checkout-index` as `git --attr-source=<empty tree> checkout-index`, where the empty tree
     is `git hash-object -t tree /dev/null`, so no attribute of the head (such as
     `working-tree-encoding`) changes the exported bytes. It deletes
     symlinks, and renames the head's Claude configuration (`.claude/`, `CLAUDE.md`,
     `.mcp.json` and the like) so that nothing in the export configures a session. It starts
     the reviewer as a subagent whose instructions are `main`'s
     `.claude/agents/pr-reviewer.md` and whose tools are Read, Grep and Glob only, and gives it
     only the PR number, the head commit and those paths. The subagent reads only the
     `main` checkout, the export and the change files, and the check before posting keeps
     any other file out of the comment. No code from the pull request runs
     in the review; CI's other jobs run the tests. The rules come from `main`, never from the
     PR, so a PR that changes them is judged by the old ones.
   - On a CLEAR, the review session posts one PR comment: this `Checked:` line, word for word
     in every summary, so the summary never shows whether a finding was left out:

     > Checked: the diff against `main`, every changed file in full with its callers and
     > tests, and every check in `REVIEW.md`, read from `main`.

     then the 🟡 and 🟣 findings that may be public (see "Public text" below), and, alone on
     its last line before the footer Claude Code adds, the marker
     `<!-- independent-review: CLEAR <full head sha> -->`. Before posting, the session runs
     `python3 scripts/checks/review-comment.py <comment> <changed files> <diff>` from the
     `main` checkout, with the list from `git diff --name-only` and the diff against `main`.
     It fails when the comment names a file the change does not touch (any path-like word
     except API paths and media types counts; reword a phrase such as "and/or"), or holds a
     value of an environment variable whose name contains `TOKEN`, `KEY`, `SECRET`,
     `HEADERS`, `PASSWORD`, `PASSWD`, `CREDENTIAL` or `AUTH` (it prints only the variable's
     name). The session also checks that every quote comes from the diff. If either check fails, it posts nothing
     and reports to the author. Once that commit's CI run has
     ended (failed jobs can be re-run only then), it re-runs the run's failed jobs; re-running
     `review-gate` alone also re-runs `ci`. On BLOCKING it posts nothing on the PR
     and reports the findings to the author. In both cases it sends its full report
     privately to the author of the change, so no finding left out of the public comment is
     lost. If an earlier review of the same head left a
     CLEAR comment, a later BLOCKING review deletes that comment, or edits its marker out,
     and then re-runs that head's `review-gate` job
     (`POST repos/<owner>/<repo>/actions/jobs/<job id>/rerun`, which also re-runs `ci`), because a
     check keeps its result until it runs again. If the re-run is refused, its report says
     so.
   - The `review-gate` job of `ci.yml` passes only when the PR has a comment by `pedro-angel`,
     posted through the Claude GitHub App, whose last line is that marker, alone on the line,
     for the exact head commit. The job removes Claude Code's footer (`---` and `_Generated by [Claude
     Code](https://claude.ai/code)_`) once from the end before it checks; any other text
     after the marker, or before it on its line, fails. Any new push, including "Update branch", is a new head and needs a new review.
   - Only the review session writes the marker. The author of a change never writes it, never
     edits a comment to add it, and never quotes it.
   - Fix every 🔴; fix or answer each 🟡; send each 🟣 to the backlog. Put what you did about
     the findings in the verdict comment of step 3.
   - The review rules are `REVIEW.md`, this file's merge gate, `.claude/agents/pr-reviewer.md`,
     and the review's parts of `.github/workflows/ci.yml`: the workflow-level keys (`on`,
     `env`, `defaults`, `permissions`, `concurrency`), the `review-gate` job and the `ci` job.
     A PR runs its own copy of `ci.yml`, so a PR that changes the review's parts of it is
     checked by its own changed copy; the review reads those changes against `main`'s rules.
     A PR that changes any review rule needs the maintainer's explicit approval of that change
     before it merges.

Merge discipline:

- Merge **one PR at a time** with a merge commit, then wait for `main`'s CI on that merge
  commit before merging the next. `ci.yml` and `docs.yml` never cancel runs
  on `main`, so every merge commit keeps a complete CI result.
- Never rewrite history on someone else's branch, never skip or disable a test to get
  green, and never push an empty commit to re-trigger CI.

## Public text and security issues

This repository is public. Everything written on GitHub (PR titles and descriptions,
comments and verdicts, commit messages, branch names, release notes, workflow output) says
what changed and why, in terms of the product and its code. It leaves out:

- a weakness that is still open;
- who or what can reach a secret, and what a misuse could do;
- pointers to private systems outside this repository.

Names the code has to show anyway, such as a secret's name in a workflow or how a workflow is
built, are fine, and so are the attribution links that tools add to commits and PR
descriptions (for example Claude Code's session and project links).

Security issues are handled by where they live:

- **In the released package:** through the repository's private vulnerability reporting and
  a draft security advisory, published with the fixed release (see `SECURITY.md`). The
  advisory's temporary private fork runs no CI and its merge ignores the ruleset, so a fix
  made there passes this merge gate by hand (`make dod`, and the reviewer run as a subagent)
  before the maintainer merges it.
- **In CI, workflows or the development process:** an ordinary pull request through this
  merge gate, with neutral text, for example "the release workflow pins the version of its build tools".
- A public review summary leaves out any finding about an open weakness entirely: no file,
  severity, count or note that something was left out. While such a finding blocks a
  commit, nothing public is posted about the review of that commit.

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
