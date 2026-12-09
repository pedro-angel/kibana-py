#!/usr/bin/env bash
# docker-up.sh -- start the Docker daemon in a Claude Code cloud VM, if it is not running.
#
# The environment cache is a filesystem snapshot: it carries the images that
# scripts/cloud-setup.sh pulled, but not the daemon that pulled them. Every cloud VM
# therefore starts with dockerd absent, and PID 1 is a Firecracker init shim rather than
# systemd -- there is no service manager to start it.
#
# Called on demand by the make targets that need Docker (`stack-start`, `dod`), because
# Claude Project threads do not run the repository's SessionStart hook, and by that hook
# (scripts/cloud-session-start.sh) for standalone cloud sessions. One copy of the logic.
#
# The same start logic also lives in scripts/cloud-setup.sh. That duplication is forced:
# the environment's bootstrap fetches that script standalone, before the repository
# exists on disk, so it cannot source anything from here.
#
# Outside a cloud VM it does nothing: CLAUDE_CODE_REMOTE is "true" only there, and a
# laptop's Docker is the user's to manage. It never fails its caller: when the daemon
# does not come up it says so, and the stack commands (or the DoD gate's BLOCKED verdict)
# surface it.

if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

if docker info >/dev/null 2>&1; then
  echo "[docker-up] docker daemon already running"
  exit 0
fi

# The snapshot also carries the setup run's /var/run/docker.pid. Its PID is meaningless
# on a freshly booted VM, but low PIDs are reused early in boot, so dockerd can find an
# unrelated live process behind it and refuse to start ("process with PID 567 is still
# running"). No dockerd is running here -- docker info just failed -- so a pidfile is
# stale by definition.
#
# dockerd's managed containerd has its own pidfile, carried the same way. When an
# unrelated live process holds that PID, dockerd logs "containerd is still running",
# waits for a socket nothing will open, and gives up ("timeout waiting for containerd to
# start"). Stale under the same condition, plus no containerd running either.
if ! pgrep -x dockerd >/dev/null 2>&1; then
  rm -f /var/run/docker.pid
  if ! pgrep -x containerd >/dev/null 2>&1; then
    rm -f /var/run/docker/containerd/containerd.pid
  fi
fi

log=/var/log/kibana-py-dockerd.log
touch "$log" 2>/dev/null || log=/tmp/kibana-py-dockerd.log
nohup dockerd >>"$log" 2>&1 &

for _ in $(seq 1 20); do
  if docker info >/dev/null 2>&1; then
    echo "[docker-up] started dockerd (server $(docker version --format '{{.Server.Version}}' 2>/dev/null))"
    exit 0
  fi
  sleep 1
done

echo "[docker-up] dockerd did not come up; see $log"
exit 0
