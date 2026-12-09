#!/usr/bin/env bash
# cloud-session-start.sh -- SessionStart hook, cloud sessions only.
#
# Brings a fresh session VM up to "can actually work on this repository": a running
# Docker daemon, and the dev environment `make setup` builds.
#
# Claude Project threads do not run this hook (they skip .claude/settings.json hooks), so
# the work itself lives where every session reaches it: scripts/docker-up.sh starts the
# daemon, and the `.venv/.setup-complete` make target builds the dev environment. The
# make targets that need either call them on demand; this hook only does it up front, so
# a standalone session starts ready. Synchronous on purpose: about a minute of session
# start, and nothing in the session runs before its tools exist.
#
# Local sessions exit at the first line. CLAUDE_CODE_REMOTE is "true" only inside a
# cloud session VM.

if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

# The repository is wherever this script lives -- not $CLAUDE_PROJECT_DIR, which in a
# session started one level up names the parent directory.
cd "$(dirname "$0")/.." || exit 0

start_docker() {
  # One copy of the logic, shared with the make targets that need Docker.
  bash scripts/docker-up.sh
}

start_dev_environment() {
  # A fresh clone has no .venv; a resumed session may already have one. The make
  # target is the same one every venv-using leaf depends on, so it builds only once.
  local log=/var/log/kibana-py-setup.log
  touch "$log" 2>/dev/null || log=/tmp/kibana-py-setup.log
  echo "[cloud-session-start] ensuring the dev environment (make setup if .venv is missing) -- about a minute"
  if make .venv/.setup-complete >>"$log" 2>&1; then
    echo "[cloud-session-start] dev environment ready (.venv)"
  else
    # Same rule as dockerd: report, never fail the session.
    echo "[cloud-session-start] make setup failed; see $log -- run 'make setup' by hand"
  fi
}

start_docker
start_dev_environment
exit 0
