#!/bin/sh
# Definition-of-Done gate: tooling-certified GO/NO-GO over the criteria declared in
# dod.config. The author (human or agent) never self-certifies "done" — this script
# does. Run it before claiming completion and ALWAYS before a release.
# Verdicts: GO (exit 0), NO-GO (1), BLOCKED (3: nothing failed, but something could
# not be certified on this host -- see run_suite). Only GO certifies.
#
# Each criterion delegates to its make leaf, so the command strings live exactly
# once, in the Makefile recipes (this repo's leaves use $(VENV_BIN) variables, which
# a shell mirror could never keep byte-identical — delegation is the mirror).
# Criteria marked `required` must pass; `n/a` are skipped (declare, don't delete, so
# the omission is a visible decision). Full logs land in /tmp/dod-<criterion>.log.
# integration/benchmark need the local Elastic Stack (their make targets start it —
# docker required); test-python-matrix uses pyenv-installed interpreters when
# available. CI runs the fast criteria on every PR; this gate is the superset a
# human runs where the infrastructure lives.
#
# Portable POSIX sh; zero deps beyond make and the project venv. `gh` is optional: it
# only lets CI evidence certify a criterion this host had to report as BLOCKED.
# Concept adapted from cmanaha/extended-superpowers (MIT).
set -u
# The criteria delegate to child `make` invocations: a leaked MAKEFLAGS from a
# parent make (`make -i dod`, `-k`, `-j` jobserver) would make children ignore
# recipe errors and flip the gate to a false GO — demonstrated, so cleared.
unset MAKEFLAGS MFLAGS
cd "$(git rev-parse --show-toplevel)" || exit 2

# --fail-fast stops at the first failing criterion. It is opt-in, and deliberately
# NOT the default: a release claim wants the whole picture, and "the first thing that
# broke" hides the rest. It is for the loop before that -- a formatting slip should
# not cost the suites' runtime to discover.
fail_fast=no
while [ $# -gt 0 ]; do
  case "$1" in
    --fail-fast) fail_fast=yes; shift ;;
    --) shift; break ;;
    -*) echo "FAIL: unknown option: $1 (usage: definition-of-done.sh [--fail-fast] [config])"; exit 2 ;;
    *) break ;;
  esac
done
cfg="${1:-dod.config}"
[ -f "$cfg" ] || { echo "FAIL: no DoD config found at: $cfg"; exit 2; }

# Fail closed on config typos: every row must be a known criterion set to
# `required` or `n/a` — a misspelled value must never silently skip a gate.
known="unit_green types_clean hygiene_hooks audit_clean sast_clean docs_strict \
vocabulary_conformant versions_consistent integration_green benchmark_green \
matrix_green changelog_entry"
while IFS= read -r line; do
  case "$line" in ''|\#*) continue ;; esac
  crit=$(printf '%s' "$line" | sed 's/[[:space:]]*=.*//')
  val=$(printf '%s' "$line" | sed 's/.*=[[:space:]]*//; s/[[:space:]]*$//')
  case " $known " in *" $crit "*) : ;; *) echo "FAIL: unknown criterion in $cfg: '$crit'"; exit 2 ;; esac
  case "$val" in required|n/a) : ;; *) echo "FAIL: criterion '$crit' has invalid value '$val' (use: required | n/a)"; exit 2 ;; esac
done <"$cfg"

req()    { grep -qE "^$1[[:space:]]*=[[:space:]]*required([[:space:]]|$)" "$cfg"; }
nogo=0
# One place records a failure, so --fail-fast cannot be honoured by some branches and
# forgotten by others.
fail() {
  nogo=1
  [ "$fail_fast" = yes ] || return 0
  echo
  echo "VERDICT: NO-GO (--fail-fast stopped at the first failing criterion --"
  echo "  run without it for the full picture before claiming a release)"
  exit 1
}
logdir="/tmp/dod-$(basename "$(pwd)")"   # per-repo: sibling gates share /tmp
mkdir -p "$logdir"
run() {
  name="$1"; shift
  if "$@" >"$logdir/$name.log" 2>&1; then
    echo "  GO    $name"
  else
    echo "  NO-GO $name  (log: $logdir/$name.log)"
    fail
  fi
}

# Suite criteria run pytest, and a fully-skipped or empty pytest run still exits 0
# -- so exit code ALONE can certify GO on zero executed tests. After a zero-exit
# run, parse the pytest summary line and NO-GO unless >=1 passed; for suites with
# no legitimate skips (allow_skips=no), also NO-GO on any skips. unit_green is
# allow_skips=no: its conditional skips (optional deps / OTel) do not fire under
# the [dev,all] env the gate installs, so a skip there signals an incomplete env.
# matrix_green's log is multi-session nox output; the parse inspects the LAST
# session only -- a coarse >=1-passed guard against an empty matrix, with
# per-interpreter coverage guaranteed separately by #29. Portable: no grep -o/-a.
# #30
#
# BLOCKED is the third outcome: the criterion could not be certified on THIS host
# because a capability it needs is missing, not because the code failed. It is
# never a GO -- the verdict is BLOCKED (exit 3) unless something certifies the
# criterion elsewhere -- but it is not a NO-GO either, so a sandbox that lacks a
# capability (cloud sessions have no IPv6 at all) still gets a usable verdict
# instead of one everybody learns to ignore. Three things block:
#   - every skip in a no-skip suite is a declared capability skip: its reason
#     starts "capability:<name>" (`make test` runs pytest -rs, so reasons are in
#     the log). Any other skip still means an incomplete env and stays NO-GO.
#   - every failed nox session failed only because its interpreter is missing
#     (the matrix provisions interpreters with uv first, so this is rare).
#   - Docker is unreachable, for the suites that need the local stack.
# A blocked unit_green/matrix_green is certified by CI evidence when it exists:
# see ci_certify below.
blocked=0
block() {
  # $1 criterion, $2 why it is blocked
  if note=$(ci_certify "$1"); then
    echo "  GO    $1  (blocked here: $2; certified by CI: $note)"
  else
    blocked=1
    echo "  BLOCKED $1  ($2; not certified by CI: $note)"
  fi
}

# CI evidence. GitHub's runners have what a cloud sandbox lacks (IPv6, every
# supported interpreter), and test.yml runs the unit suite on each supported Python
# for every commit on main and every PR. So a blocked unit_green/matrix_green is GO
# when, for the exact commit being certified, every "Unit/Lint/Type Python <v>" check
# run (one per version in noxfile.py) concluded success AND each job's pytest
# summary shows 0 skipped -- a skip there would mean CI did not certify the test
# either. Only certifies a clean, committed tree (CI tested the commit, not your
# edits). integration/benchmark get no CI evidence: no workflow runs their full
# suites (integration-probe takes a -k selection; release.yml runs -m "not flaky"),
# so accepting either would certify less than the criterion asks.
# Needs `gh` with API access; without it a blocked criterion stays BLOCKED.
ci_certify() {
  case "$1" in unit_green|matrix_green) : ;; *) echo "no CI job runs this suite in full"; return 1 ;; esac
  command -v gh >/dev/null 2>&1 || { echo "gh not installed"; return 1; }
  if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    echo "working tree has uncommitted changes"; return 1
  fi
  sha=$(git rev-parse HEAD)
  repo=$(git config --get remote.origin.url | sed 's#\.git$##; s#.*[/:]\([^/:]*/[^/]*\)$#\1#')
  versions=$(sed -n 's/.*@nox.session(python=\[\(.*\)\]).*/\1/p' noxfile.py | tr -d '" ' | tr ',' ' ')
  [ -n "$versions" ] || { echo "no supported Pythons found in noxfile.py"; return 1; }
  runs=$(gh api "repos/$repo/commits/$sha/check-runs?per_page=100" \
    --jq '.check_runs[] | select(.name | startswith("Unit/Lint/Type Python ")) | "\(.name|ltrimstr("Unit/Lint/Type Python "))|\(.status)|\(.conclusion)|\(.id)"' 2>/dev/null) \
    || { echo "could not read check runs for $sha"; return 1; }
  for v in $versions; do
    row=$(printf '%s\n' "$runs" | grep "^$v|" | head -1)
    [ -n "$row" ] || { echo "no Unit/Lint/Type Python $v run on $sha"; return 1; }
    case "$row" in "$v|completed|success|"*) : ;; *) echo "Unit/Lint/Type Python $v is not a completed success on $sha"; return 1 ;; esac
    job=${row##*|}
    ci_summary=$(gh api "repos/$repo/actions/jobs/$job/logs" 2>/dev/null | grep -E '[0-9]+ passed' | tail -1)
    [ -n "$ci_summary" ] || { echo "no pytest summary in the Python $v job log"; return 1; }
    case "$ci_summary" in *skipped*) echo "the Python $v job skipped tests too"; return 1 ;; esac
  done
  echo "Unit/Lint/Type passed with 0 skips on Python $(printf '%s' "$versions" | sed 's/ /, /g') at $(printf '%s' "$sha" | cut -c1-7)"
}

# Sum of the counts of declared capability skips in a pytest -rs log, and their names.
capability_skip_count() {
  grep -E '^SKIPPED \[[0-9]+\] .*: capability:' "$1" | sed 's/^SKIPPED \[\([0-9]*\)\].*/\1/' |
    awk '{ s += $1 } END { print s + 0 }'
}
capability_names() {
  grep -E '^SKIPPED \[[0-9]+\] .*: capability:' "$1" | sed 's/.*: \(capability:[A-Za-z0-9_-]*\).*/\1/' |
    sort -u | paste -sd, -
}

run_suite() {
  name="$1"; allow_skips="$2"; shift 2
  if ! "$@" >"$logdir/$name.log" 2>&1; then
    # A nox matrix whose only failures are missing interpreters is blocked, not failed.
    sessions_failed=$(grep -cE '^nox > Session .* failed' "$logdir/$name.log")
    interp_missing=$(grep -cE '^nox > Session .* failed: Python interpreter .* not found' "$logdir/$name.log")
    if [ "$sessions_failed" -gt 0 ] && [ "$sessions_failed" -eq "$interp_missing" ]; then
      missing=$(grep -E '^nox > Session .* failed: Python interpreter .* not found' "$logdir/$name.log" |
        sed 's/.*Python interpreter \([^ ]*\) not found.*/\1/' | paste -sd, -)
      block "$name" "interpreter(s) $missing missing; log: $logdir/$name.log"
      return
    fi
    echo "  NO-GO $name  (log: $logdir/$name.log)"
    fail
    return
  fi
  summary=$(grep -E '[0-9]+ (passed|skipped|failed|error|deselected)|no tests ran' "$logdir/$name.log" | tail -1)
  passed=$(printf '%s\n' "$summary" | sed -n 's/ passed.*//p' | sed 's/.*[^0-9]//')
  skipped=$(printf '%s\n' "$summary" | sed -n 's/ skipped.*//p' | sed 's/.*[^0-9]//')
  passed=${passed:-0}; skipped=${skipped:-0}
  if [ "$passed" -lt 1 ]; then
    echo "  NO-GO $name  (exit 0 but 0 tests passed -- empty/all-skipped run; log: $logdir/$name.log)"
    fail
  elif [ "$allow_skips" = no ] && [ "$skipped" -gt 0 ]; then
    if [ "$(capability_skip_count "$logdir/$name.log")" -eq "$skipped" ]; then
      block "$name" "$passed passed, $skipped skipped for a missing host $(capability_names "$logdir/$name.log"); log: $logdir/$name.log"
    else
      echo "  NO-GO $name  (exit 0, $passed passed, but $skipped skipped in a no-skip suite; log: $logdir/$name.log)"
      fail
    fi
  else
    echo "  GO    $name  ($passed passed, $skipped skipped)"
  fi
}

# The stack suites need Docker; without a reachable daemon they are blocked, not failed.
run_stack_suite() {
  name="$1"; shift
  if ! docker info >/dev/null 2>&1; then
    block "$name" "Docker daemon unreachable, the local stack cannot start"
    return
  fi
  run_suite "$name" "$@"
}

echo "Definition-of-Done gate ($cfg)"

# Criteria run cheapest first. The verdict is the same either way -- every required
# criterion runs unless --fail-fast cuts the run short -- but the ORDER decides how
# long you wait to learn something is broken: a formatting slip used to surface only
# after the integration suite had run. Suites that need Docker come last, so a
# machine with no daemon still gets a full static report before it hits them.

# --- seconds: no subprocess, or one short local one -------------------------
if req changelog_entry; then
  if [ -f CHANGELOG.md ] && grep -qiE '^## (\[?unreleased|\[?[0-9]+\.[0-9]+\.[0-9]+)' CHANGELOG.md; then
    echo "  GO    changelog_entry"
  else
    echo "  NO-GO changelog_entry  (CHANGELOG.md missing or has no release section)"
    fail
  fi
fi
if req versions_consistent;    then run versions_consistent    make versions; fi
if req vocabulary_conformant;  then run vocabulary_conformant  make vocabulary; fi

# --- tens of seconds: static analysis over the tree -------------------------
if req sast_clean;             then run sast_clean             make sast; fi
if req types_clean;            then run types_clean            make lint; fi
if req hygiene_hooks;          then run hygiene_hooks          make hooks; fi

# --- a minute or more, and these reach the network --------------------------
if req audit_clean;            then run audit_clean            make audit; fi
if req docs_strict;            then run docs_strict            make docs; fi

# --- minutes: the unit suite, then the same suite across every interpreter --
if req unit_green;             then run_suite unit_green        no  make test; fi
if req matrix_green;           then run_suite matrix_green      yes make test-python-matrix; fi

# --- the suites that need a live stack (docker) -----------------------------
# benchmark before integration: 14 tests against 772. Both start the stack through
# stack-start, so neither depends on the other having left one running.
if req benchmark_green;        then run_stack_suite benchmark_green   yes make test-benchmark; fi
if req integration_green;      then run_stack_suite integration_green yes make test-integration; fi

# Exit codes: 0 GO, 1 NO-GO, 2 usage/config error, 3 BLOCKED. NO-GO outranks BLOCKED:
# a real failure is reported as one whatever else could not run.
if [ "$nogo" -ne 0 ]; then
  echo "VERDICT: NO-GO (fix the criteria above, or mark them n/a in $cfg as a visible decision)"
  exit 1
elif [ "$blocked" -ne 0 ]; then
  echo "VERDICT: BLOCKED (nothing failed, but the criteria above could not be certified on this"
  echo "  host -- not a GO: certify them where the capability exists, or push and let CI certify)"
  exit 3
else
  echo "VERDICT: GO"
fi
