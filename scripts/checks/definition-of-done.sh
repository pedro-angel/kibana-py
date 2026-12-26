#!/bin/sh
# Definition-of-Done gate: tooling-certified GO/NO-GO over the criteria declared in
# dod.config. The author (human or agent) never self-certifies "done" — this script
# does. Run it before claiming completion and ALWAYS before a release.
# Verdicts: GO (exit 0), NO-GO (1), BLOCKED (3: nothing failed, but something could
# not be certified on this host -- see run_suite). Only GO certifies. A GO is recorded
# for the commit the checks started at (scripts/independent-review.sh record-go), which
# the push of that commit to an open PR requires. The fast checks (every criterion that
# needs no live service) run first; when one fails the run stops before the stack suites,
# and when all pass a quick GO is recorded (record-quick-go), which is enough to hand the
# commit over to the independent review while the stack suites run. Both are recorded
# only for a run of the full dod.config, never for a subset. Such a run first removes what an
# earlier run recorded for the commit (drop-go), so the last run counts. A run that starts
# with uncommitted files checks other content than the commit, so it changes no record.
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
# Not part of the GO: the unit tests marked `ipv6`, which need IPv6 on the host (cloud
# sessions have none). `make test` leaves them out; CI's unit jobs run them on every PR,
# and the release steps on a machine with IPv6.
#
# Portable POSIX sh; zero deps beyond make, the project venv and git. Recording the GO
# runs scripts/independent-review.sh, which needs bash.
# Concept adapted from cmanaha/extended-superpowers (MIT).
set -u
# The criteria delegate to child `make` invocations: a leaked MAKEFLAGS from a
# parent make (`make -i dod`, `-k`, `-j` jobserver) would make children ignore
# recipe errors and flip the gate to a false GO — demonstrated, so cleared.
unset MAKEFLAGS MFLAGS
cd "$(git rev-parse --show-toplevel)" || exit 2
# The commit the checks run on, read before the first one: the GO is recorded for it, and
# record-go refuses when HEAD moved or the tree changed during the run.
dod_head=$(git rev-parse HEAD) || exit 2

# --fail-fast stops at the first failing criterion. It is opt-in: without it every fast
# criterion still runs, so one report lists all their failures, and the stack suites
# run only when they all passed.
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
# never a GO -- the verdict is BLOCKED (exit 3), and nothing certifies the criterion
# from elsewhere -- but it is not a NO-GO either, so a host that lacks a capability
# still gets a usable verdict instead of one everybody learns to ignore. Three things block:
#   - every skip in a no-skip suite is a declared capability skip: its reason
#     starts "capability:<name>" (`make test` runs pytest -rs, so reasons are in
#     the log). Any other skip still means an incomplete env and stays NO-GO.
#   - every failed nox session failed only because its interpreter is missing
#     (the matrix provisions interpreters with uv first, so this is rare).
#   - Docker is unreachable, for the suites that need the local stack.
# Nothing outside this host certifies a blocked criterion: every check runs before the
# push, so run the gate where the capability exists.
blocked=0
block() {
  # $1 criterion, $2 why it is blocked
  blocked=1
  echo "  BLOCKED $1  ($2)"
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

# Only a run that can record a GO, below, removes the one of an earlier run.
changes=
if [ "$cfg" = dod.config ]; then
  changes=$(git status --porcelain --untracked-files=normal) || {
    echo "FAIL: cannot read the state of the working tree (git status); no check ran"
    exit 2
  }
  [ -n "$changes" ] || scripts/independent-review.sh drop-go "$dod_head" || {
    echo "FAIL: cannot remove the record of an earlier run on $dod_head; no check ran"
    exit 2
  }
fi

echo "Definition-of-Done gate ($cfg) at $dod_head"
echo "  (the unit tests marked ipv6 are not part of this GO: CI runs them on every PR,"
echo "  and the release steps on a machine with IPv6)"

# Criteria run cheapest first. Every fast criterion runs unless --fail-fast cuts the
# run short, so the report covers them all; a failure among them then stops the run
# before the suites that need Docker, which come last.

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

# --- end of the fast checks -------------------------------------------------
# A failure so far stops the run: the stack suites take most of the gate's time, and
# the fix is a new commit that needs the gate again anyway.
if [ "$nogo" -ne 0 ]; then
  echo "VERDICT: NO-GO (a fast check failed, so the stack suites did not run; fix it, or mark"
  echo "  it n/a in $cfg as a visible decision)"
  exit 1
fi
if [ "$blocked" -eq 0 ] && [ "$cfg" = dod.config ]; then
  if [ -n "$changes" ]; then
    echo "VERDICT: NO-GO (the fast checks passed, but there were uncommitted files when the run"
    echo "  started, so it says nothing about $dod_head; the stack suites did not run)"
    exit 1
  fi
  # Refused when HEAD moved or the tree changed since the run started; the GO at the end
  # would be refused for the same reason, so the stack suites would run for nothing.
  scripts/independent-review.sh record-quick-go "$dod_head" || {
    echo "VERDICT: NO-GO (the fast checks passed, but no quick GO could be recorded for $dod_head;"
    echo "  the stack suites did not run)"
    exit 1
  }
  echo "  QUICK GO recorded for $dod_head: it can be handed over to the review now"
fi

# --- the suites that need a live stack (docker) -----------------------------
# benchmark before integration: 14 tests against 772. Both start the stack through
# stack-start, so neither depends on the other having left one running.
if req benchmark_green;        then run_stack_suite benchmark_green   yes make test-benchmark; fi
if req integration_green;      then run_stack_suite integration_green yes make test-integration; fi

# Exit codes: 0 GO, 1 NO-GO, 3 BLOCKED, and 2 when no check ran: a usage or config error, git
# cannot read HEAD or the working tree, or the record of an earlier run cannot be removed.
# NO-GO outranks BLOCKED: a real failure is reported as one whatever else could not run.
if [ "$nogo" -ne 0 ]; then
  echo "VERDICT: NO-GO (fix the criteria above, or mark them n/a in $cfg as a visible decision)"
  exit 1
elif [ "$blocked" -ne 0 ]; then
  echo "VERDICT: BLOCKED (nothing failed, but the criteria above could not be certified on this"
  echo "  host -- not a GO: run the gate where the capability exists)"
  exit 3
fi
# A run of a subset of the criteria is no GO for the commit.
if [ "$cfg" = dod.config ]; then
  scripts/independent-review.sh record-go "$dod_head" || {
    echo "VERDICT: NO-GO (every criterion passed, but the GO could not be recorded for $dod_head)"
    exit 1
  }
fi
echo "VERDICT: GO"
