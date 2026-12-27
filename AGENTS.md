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

Every check runs before the push that puts a commit on a PR, and CI repeats it as a failsafe. So
a red CI run on a PR means something unexpected happened: find its cause before you fix it. For
each new head of a PR, in this order:

1. **The Definition-of-Done gate says GO** on a clean checkout of the commit: `make dod`
   (criteria in `dod.config`, script in `scripts/checks/definition-of-done.sh`). A GO is
   recorded for the commit in the clone's `.git`, for every worktree of that clone, only for
   a run of the full `dod.config`. A new run that starts without uncommitted files first
   removes the record of an earlier run on that commit, so, of runs one after the other, the
   last one counts; a run that starts with uncommitted files changes no record and never says
   GO.
   - The fast checks run first: every criterion that needs no live service (static checks,
     hooks, audit, docs, the unit suite and the Python matrix, about 14 minutes). If one fails,
     the gate stops with NO-GO before the stack suites. When they all pass it records a
     quick GO for the commit (`record-quick-go`) and goes on with the benchmark and
     integration suites. The quick GO is enough for the hand-over of step 2, so the review
     runs while the stack suites do; the push of step 3 still needs the full GO.
   - Verdicts are `GO`, `NO-GO` and `BLOCKED` (exit 3). `BLOCKED` means the host cannot run
     a criterion (a missing Python interpreter, or no Docker for the stack suites); it is
     never a pass, and nothing certifies it from elsewhere: run the gate where the capability
     exists.
   - Not part of the GO: the unit tests marked `ipv6`, which need IPv6 on the host, which
     cloud sessions lack. `make test` leaves them out and they fail rather than skip without
     IPv6. CI's unit jobs run them on every PR, which `ci` requires, and the release steps run
     them on a machine with IPv6 (Releases, below).
   - The full gate takes about 45 minutes with the local stack up, longer than a cloud
     session's default 30-minute limit for a background command; give it a longer timeout.
     A run that dies on a time limit has no verdict; rerun it.
   - Never report or merge on a partial or faked GO. If a step fails, find out why. A timing
     flake counts only after it passes on rerun with no code change, and you say so.
2. **The independent review is CLEAR for that exact commit**, with no 🔴 finding that stands: see
   [The independent review](#the-independent-review) below. The author runs
   `scripts/independent-review.sh hand-over <new folder>` with a folder in the project's files,
   and gives the main chat the folder and the full commit id. For a PR that is not open yet,
   add its title and the file with its description:
   `hand-over <new folder> "<title>" <body file>`. The description lists each change in
   behaviour that a caller, a contributor or a releaser can observe, with its test and the words
   of the changelog entry that say it, or the clause of the Changelog Policy that exempts it.
   Before every hand-over, also after a fix, make the list again and check each sentence of the
   entry against the code. For a changed script that a contributor or a user runs, one line says
   how it ran with the defaults that its documentation gives and with earlier settings.
   `hand-over` accepts the quick GO of step 1. If the stack suites then fail, the fix is a new
   commit and needs a new review. `hand-over` prints which files the change touches: look for one
   that does not belong.
3. **Push**, once the review has posted its comment:
   - an open PR: `scripts/independent-review.sh push`;
   - a new PR: `scripts/independent-review.sh open "<title>" <body file>`, with the same title
     and description. It pushes the branch and opens the PR from the issue that holds the
     CLEAR comment, so CI's first run finds it. If the PR will not be opened, run
     `withdraw <commit>`, which deletes that comment and closes the issue.

   Both need the recorded GO (for a clean merge of `main`, below, its own or that of the commit
   it merges into), and both exit 3 while there is no CLEAR yet: wait for the review's message, do
   not poll.
4. **CI is green** on the PR head. `.github/workflows/ci.yml` holds every CI job. Its `ci` job
   runs even when another job failed or was skipped, and passes only when every other job in
   `ci.yml` succeeded, `review-gate` included. The `main` ruleset requires `ci` alone, and requires the branch to
   be up to date with `main`.
5. **Post the verdict on the PR** as a comment: each criterion's result, test counts, what you
   did about each of the review's findings (step 2), and anything unusual (a rerun, and why).
   Follow "Public text" below: a finding about an open weakness, which the report marks
   `(not public)`, stays out of it entirely.
6. **The shared review script is the shared version.** If the pull request changes the shared
   review script or its test (`scripts/independent-review.sh`,
   `scripts/test_independent_review.py`), the maintainer has both files at the PR head compared
   byte for byte with their shared version, and the author posts the result as a comment on the
   pull request before the merge. If a file differs, the pull request is not merged.

A branch with no open PR runs no CI, so you may push work there at any time. The git pre-push
hook refuses a push to a branch with an open PR unless the commit has a recorded GO and a CLEAR
marker on that PR, or only merges `main` into a CLEAR head, with a GO for either commit (below).
The make targets that commit, test or push install it, but not in a clone whose `origin` belongs
to someone else, such as a fork: there they say so. A clone that still has pre-commit's own pre-push hook from an older
`make setup` reports "another hook" until `pre-commit uninstall -t pre-push` is run once. A
push to another owner's repository is not checked, and the hook takes the old URL of a
repository that was transferred from another owner for one; `review-gate` checks the commit
either way. For any other push the hook asks GitHub about the branch, so it needs `gh` and
`jq`, signed in, also for a branch with no PR. The script needs git 2.41 or later, and so does
the hook once the branch has an open PR. In a checkout without the script (a branch from before
it) the hook fetches `main` and runs its copy. Never push with `--no-verify`.

The GO records, the quick GO records and the review's `block` records are files in the `.git`
of one clone. They are a local aid, not evidence: the verdict comment of step 5 is. A clone
that is gone takes its records with it, so `make dod` runs again in a new one. The review
folder (`prepare`'s `<dir>`) lives in the review thread's own clone, outside the project's
shared files, which other threads can write, and outside anything the reviewed change can
write. When `main`'s review rules changed after a PR branched, merge `main` into it before
the hand-over, so the review and a later "Update branch" work from the same rules.

Two cases differ:

- **A head that only merges `main`** into a CLEAR head, without a conflict, keeps that CLEAR
  and needs no new review ("Update branch", or a local merge you push with `push`). To be pushed
  it needs a recorded GO, its own or the CLEAR commit's, because the review may have started
  from a quick one. `review-gate` checks it: the merge's second parent is in `main`'s history on
  GitHub, the tree is exactly what `git merge-tree` makes of the two parents, and repeated
  merges are walked back to the commit with the marker. A merge that resolved a conflict, or
  that brings in a change to the review rules from `main`, needs a new review. The reviewer has
  not seen how the PR fits the new `main`; CI's tests check that. The final head of a PR still
  needs a GO before the merge: run `make dod` on it and post the verdict (step 5).
- **Dependabot** pushes its own heads, so they reach the PR first. The review takes the PR number
  instead of a folder, and `rerun <dir>` re-runs `review-gate` after its CLEAR.

Merge **one PR at a time** with a merge commit, then wait for `main`'s CI on that merge
commit before merging the next. `ci.yml` and `docs.yml` never cancel runs on `main`, so every
merge commit keeps a complete CI result. Never rewrite history on someone else's branch,
never skip or disable a test to get green, and never push an empty commit to re-trigger CI.

### The independent review

It runs outside CI, in a thread separate from the one that wrote the change, which never reviews
its own work. The project's main chat starts it. No Claude token is stored in GitHub.

- **The script.** The review thread runs `scripts/independent-review.sh` from a checkout of
  `origin/main`, after `git fetch origin main`. The script refuses to prepare a review when it
  differs from `origin/main`'s copy, so a PR cannot bring the script that reviews it. The steps
  are `prepare <folder> <full commit> <new dir>`, `run <dir>` and, on CLEAR, `post <dir>`.
- **Export (`prepare`).** It fetches `main`, then the commit from the hand-over's git bundle
  into a ref of its own, and stops unless that is the exact commit it was asked to review:
  other threads can write the project's files. It writes `main` and the commit as plain files,
  with the change files next to them: the diff from the merge base with `main`, the list of
  changed files, the commit messages, and the branch name, title and description. The export
  holds every tracked file byte for byte whatever the head's `.gitattributes` says, so it never
  uses `git archive`. It deletes the head's symlinks and renames its Claude configuration
  (`.claude/`, `.claude.json`, `.mcp.json`, `CLAUDE.md`, `CLAUDE.local.md` and `AGENTS.md`, in any
  case), so nothing in it configures a session, and tells the reviewer which paths in `moved.txt`.
  It refuses a changed file with a quote, a backslash or a control character in its name.
- **Review (`run`).** Two reviewers read every change side by side, one on Claude Opus and one on
  Claude Sonnet: the names and exact models are `REVIEWERS` in the script. Each is a headless
  process, `claude -p --restricted --tools Read,Grep,Glob --strict-mcp-config`, with the text of
  `main`'s `.claude/agents/pr-reviewer.md` as its system prompt. It can read only the export,
  `main` and the change files, and does not see the other one's report. No code from the PR runs
  in the review; `make dod` and CI run the tests. The rules come from `main`, so a PR that changes
  them is judged by the old ones. When a reviewer's Read calls left lines out, or its findings are
  not in their form (see Verdict), `run` resumes the same session with the same limits, at most
  twice, says what is missing, and asks it to grade every finding again. It names a changed file
  by its line in `files.txt`, and a line of the report by its number and what is wrong with it, so
  no text from the PR reaches the prompt, and does not ask twice for the same list of lines. The
  last report counts, and `record.md` shows every round's of both. There is no resume after a
  report that may block: one with a 🔴 anywhere, with a finding graded too low, with a line about
  the verdict that is not exactly `Verdict: CLEAR` or `Verdict: INCOMPLETE`, or with no verdict
  line and the word "blocking". Any other report without a verdict line counts as unfinished here.
  Both reviewers always finish, also when the other one blocks or fails. `run` again starts only a
  reviewer whose report is missing or INCOMPLETE; a finished one keeps its report.
- **Verdict.** The change is BLOCKING when one of the two reports is, CLEAR only when both are,
  and INCOMPLETE otherwise, also when a reviewer failed. A report is BLOCKING when it has a 🔴
  finding, a finding graded too low, or no single `Verdict: CLEAR` line. A finding is graded too
  low when it names a rule of `main`'s `REVIEW.md` that ends with "A breach is 🔴." and is not 🔴.
  INCOMPLETE instead when only that line is missing: the report has no 🔴 anywhere and no other
  line about the verdict, and it says `Verdict: INCOMPLETE`, or has no verdict line and does not
  call itself blocking. INCOMPLETE too when its `Read in full:` list is not exactly the changed
  files; when it has no `Review-rule changes:` section; when its findings are not in the form that
  the reviewer agent file gives, each with a rule of `REVIEW.md` or `[none]` (it needs one line
  `Findings: none`, or one line `Findings` with only findings under it, and no other line that
  starts with the word "Finding" or "Findings", except one that is only the name of a changed
  file, or a bullet under `Review-rule changes:` or `Changelog:` that starts with "Findings" and
  goes on as a sentence), or another line names a rule that blocks as `[<Name>]`; when the
  reviewer did not read everything; or when its log names another model than its own in
  `REVIEWERS`, because Claude Code can move a request to another one by itself, and then there is
  no resume either: `run` again, and post nothing. Otherwise CLEAR. So before `post`, the review
  thread reads both reports whole, and every finding that says `[none]` in every round of
  `record.md`, and uses `block` (below) when one breaks a rule that blocks. What was read is taken
  from the reviewer's own log (`stream.jsonl`), not from its report: the results of its Read calls
  must hold every line of the diff, of `main`'s `REVIEW.md` and of each changed file (`main`'s copy
  of a deleted file). A run of bytes that are not UTF-8 counts as one character, and a NUL as a
  space. A symlink or a submodule is read in the diff, and an image counts when Read returned it as
  one. Any other file that Read does not return line by line, such as an archive, a PDF or a
  notebook, keeps the review INCOMPLETE, and so does a single line longer than the reviewer's
  context. When the review thread itself finds a 🔴 that the report misses or grades lower, it
  records that with `block <dir> "<reason>"`. In that clone the verdict of that commit is then
  BLOCKING, whatever a later run or a recheck says, in a new folder too.
- **A finding that seems wrong (`recheck`).** The author of the change may hold that a blocking
  finding is wrong. For a PR from outside, the thread that takes it through this gate may. It
  names the finding to the review thread, without its reasons, and the review thread runs
  `recheck <dir> <finding>` with the finding's name from `verdict`, such as `opus-1`. Two judges, new
  sessions on the reviewers' two models with the reviewers' limits, read the code for it side by
  side. They get the words of the finding, and not who wrote it, that somebody doubts it, or each
  other's answer. Each says that it is right, false, or true but not blocking. The finding is
  lifted only when both answered and neither says that it is right. An answer that lifts counts
  only in its fixed form, and when that judge's own Read calls returned the lines it names. A
  judge that failed or ran on another model gave no answer, and only that one runs again. A
  finding with two answers does not go to the judges again in that review. The same defect in both
  reports is two findings, and each goes to the judges on its own. Run one `recheck` at a time in
  a folder, and no `run` beside it: two of them could resume the same reviewer.
  - Only a finding that the script lists as blocking can be lifted: a 🔴, or one graded too low. A
    `block` stays over every lift.
  - When every blocking finding of a report is lifted, the report counts as CLEAR if its one
    verdict line fits, `Verdict: BLOCKING (n 🔴)` with the number of 🔴 that the script found, or
    `Verdict: CLEAR` when it found none, and if no 🔴 stands anywhere else in it. Otherwise it
    stays BLOCKING, and the way on is a review in a new folder from `prepare`, unless a finding of
    the other report still blocks or a `block` stands. `verdict` names the way on. After a lift the
    review thread reads that report again before `post`, and uses `block` when anything else in it
    says that the change must not merge.
  - When the rest of a report that would count as CLEAR is not complete, it is INCOMPLETE, or
    stays BLOCKING when it has other words about a verdict. An INCOMPLETE one goes on in its
    session at once, at most two resumes. If that does not complete it, `run` starts the reviewer
    again, as after any INCOMPLETE report, and `record.md` keeps the earlier one. Neither happens
    while a `block` stands. In the new report a finding in the same words stays lifted; in other
    words it is a new one.
  - `record.md` keeps the finding and both answers. The public comment stays the same. The verdict
    comment on the PR says that a finding was lifted only when that finding may be public;
    otherwise it says nothing about it.
- **On CLEAR (`post`)**, one comment goes on the open PR or, for a PR that is not open yet, on a
  new issue with its title and description. A PR that was opened after `prepare` must have the
  title and description the reviewer read, or nothing is posted. The comment is exactly the line
  below and then the marker `<!-- independent-review: CLEAR <full head sha> -->`, alone on the
  last line before Claude Code's comment footer. It never holds findings or any other text: the
  script writes it all from fixed text and the commit id, compares it with the line below before
  posting, and reads GitHub's copy back. If that copy says anything else, the script deletes the
  comment, re-runs `review-gate` and fails, so no marker stays that failed its check.

  > Checked: the diff against `main` and every changed file in full, under `REVIEW.md` from
  > `main`.

  Each part of the line has its check under Verdict above, and nothing goes into it without one.
  It says that the text reached the reviewer, not how well the reviewer judged it. For a
  submodule, "in full" means the commit it moves to, not the contents of that repository;
  the report says so.

- **On BLOCKING**, nothing is posted. If an earlier review left a CLEAR comment for the same
  commit, `revoke <dir>` deletes it and re-runs the PR's `review-gate` job, because a check
  keeps its result until it runs again. When the blocked commit only merges `main` into a CLEAR
  one, `revoke` deletes the comment of that one.
- **In both cases** the thread keeps `record.md` (every round's full report, what was read, the
  head commit and the session ids) and each `stream.jsonl` in the project's files and sends the
  author every finding, also one that a later round dropped. A report on a PR that was written
  outside the project, such as Dependabot's, goes to the thread that takes that PR through this
  gate. Fix every 🔴 that was not lifted by a recheck. A 🔴 in an unchanged copy of the shared review
  script or its test is corrected in the shared version, and the pull request waits for the new
  copy. Fix or answer each 🟡; report each 🟣 to the main chat for the backlog. Put what you did
  about the findings in the verdict comment (step 5).
- **The gate.** The `review-gate` job of `ci.yml` passes only when a PR comment by
  `pedro-angel`, posted through the Claude GitHub App, has that marker for the exact head commit
  alone on its last line, or when the head only merges `main` into such a commit. It removes
  Claude Code's footer (`---` and `_Generated by [Claude Code](https://claude.ai/code)_`) once
  before it looks. It checks the account, the app and the commit. A marker the maintainer
  types on GitHub himself does not pass, because it does not come through the app. Only the
  review thread writes the marker: the author of a change never writes, adds or quotes it.
- **Re-runs.** After a review, re-run only `review-gate` (`rerun <dir>`), which re-runs `ci` with
  it. Never re-run all failed jobs: a real failure would be retried as if it were the gate.
- **Review rules** are `REVIEW.md`, this "Before you merge" section, "Public text and security
  issues" below, `.claude/agents/pr-reviewer.md`, `scripts/independent-review.sh` (the pre-push hook
  included), and the review's parts of `ci.yml`: its workflow-level keys (`on`, `env`,
  `defaults`, `permissions`, `concurrency`) and the jobs `review-gate` and `ci`. A PR runs its
  own copy of `ci.yml`, so a PR that changes those parts is checked by its changed copy; the
  review judges the change by `main`'s rules. A PR that changes any review rule lists each
  change in its description, so the maintainer sees them, and needs his explicit approval
  before it merges.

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
  made there passes this merge gate by hand (`make dod`, and both reviewers of "The independent
  review" run on an export of the fix) before the maintainer merges it.
- **In CI, workflows or the development process:** an ordinary pull request through this
  merge gate, with neutral text, for example "the release workflow pins the version of its build tools".
- The public review comment holds no findings ("The independent review" above). A
  merge-gate verdict leaves out any finding about an open weakness entirely: no file,
  severity, count or note that something was left out. While such a finding blocks a commit,
  nothing public is posted about the review of that commit.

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
- Before giving him that command, run the whole unit suite, the `ipv6` tests included, at
  the release commit on a machine with IPv6 (`make setup`, then `.venv/bin/pytest
  tests/unit/`) and confirm 0 failed and 0 skipped. `make dod`'s GO does not cover the
  `ipv6` tests; CI runs them on every PR, and this run covers the release commit. Cloud
  sessions have no IPv6, so the owner agent runs it on a machine with IPv6 through a remote
  session; if it cannot reach one, it asks the maintainer. Rerun it if anything besides the
  version bump lands before the tag.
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
