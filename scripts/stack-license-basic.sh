#!/usr/bin/env bash
# Move a running local or CI stack from its trial license to Basic, and wait until
# Kibana enforces it.
#
# The stacks this repository starts run a 30-day trial, so the integration suite
# never sees a Basic refusal. The Basic-license workflow calls this after
# ci-stack-up.sh. It cannot be undone on that stack: Elasticsearch allows one trial
# per cluster, so going back means a fresh stack (`docker compose down -v`).
#
# Kibana picks up a license change on its next poll, not at once: probing before
# that sees the old license (measured on 9.6.0: calls still succeeded 5 s after
# start_basic). So this waits until a Platinum-gated read, the SLO list, answers
# 403. The SLO API exists on every supported line, and reading it changes nothing.
set -euo pipefail

here="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck disable=SC1091
set -a; . "$here/elastic-start-local/.env"; set +a
auth="elastic:${ES_LOCAL_PASSWORD}"

curl -sS -f -u "$auth" -X POST \
  "http://localhost:9200/_license/start_basic?acknowledge=true"
echo

deadline=$(( $(date +%s) + 180 ))
while :; do
  code="$(curl -s -o /dev/null -w '%{http_code}' -u "$auth" \
    http://localhost:5601/api/observability/slos || echo 000)"
  if [ "$code" = 403 ]; then
    echo "Kibana enforces the Basic license (SLO list answers 403)"
    exit 0
  fi
  if [ "$(date +%s)" -gt "$deadline" ]; then
    echo "Kibana still answers $code to the SLO list 180 s after start_basic" >&2
    exit 1
  fi
  sleep 3
done
