# Evidence — moving the pins to Kibana 9.4.10 and 9.5.7

**Date:** 2026-11-29
**Machine:** Claude Code cloud session VM (weekly version-watch routine), x86_64, Docker from the
session image, the repo's `.venv` from `make setup`.
**Commit under test:** the pin commit `172c97e` on `claude/awesome-wright-9xiv8q`.

## Why

```text
$ python3 scripts/checks/supported-versions.py --latest
Kibana support currency (source: kibana/_compat.py)
  DRIFT    9.5: pinned 9.5.6, latest released 9.5.7
  DRIFT    9.4: pinned 9.4.9, latest released 9.4.10
```

The set of lines does not change, so this is the patch procedure in
`docs/source/development/version-support.md`: no support decision, but a live run on both pins.
In flight, as `-SNAPSHOT` tags only: 9.6.0 and 9.7.0. No 9.4.11, no 9.5.8, no 10.x.

## Method

```bash
ES_LOCAL_VERSION=<pin> ./scripts/ci-stack-up.sh
export ES_LOCAL_API_KEY=...   # minted per cloud-environment.md
python -m pytest tests/integration/ -q -p no:randomly -p no:cacheprovider \
  -o addopts="" -m "not flaky" --timeout=180 --timeout-method=signal -ra
```

Between the two pins the stack was taken down with its volumes (`docker compose down -v`),
because Elasticsearch refuses to boot 9.4 on data written by 9.5. `/api/status` reported
`9.5.7` and `9.4.10` respectively before each run. Neither image was in the session snapshot
(it carries 9.5.6 and 9.4.9), so each stack-up time includes the pull.

## Result

| Pin | Stack up | Collected | Passed | Failed | Errors | Skipped | Wall |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 9.5.7 | 86s | 768 | 750 | 0 | 0 | 18 | 21m57s |
| 9.4.10 | 76s | 768 | 749 | 0 | 0 | 19 | 21m41s |

Both full runs are on the pin commit, with no change to the client or to the tests: this move
found no divergence. The counts are identical to the 9.5.6 / 9.4.9 runs in
`multi-version-9.4.9-9.5.6.md`.

Skips are the expected set, the same on both pins: the three ELSER tests
(`test_security_ai_assistant_integration.py:342` and `:398`, `test_streams_integration.py:246`;
Elasticsearch rejects the session proxy CA), eleven OTLP tests with no endpoint configured, two
tests with no LLM backend, and two agent-builder tests whose backing index or feature flag is
absent on a fresh stack. The one per-pin difference is
`TestRemovedCapabilities::test_the_error_names_where_the_capability_does_exist`
(`test_version_compat_integration.py:381`), which passes on 9.5.7 and skips on 9.4.10
(`the endpoint is routed on 9.4; nothing to refuse`).

The two server answers that 9.5.6 changed (`fleet_epm.authorize_transforms` on a package that is
not installed, `osquery.get_live_query` on an unknown id) were not re-measured call by call. Their
tests accept both the earlier and the 9.5.6 answer and passed on both pins, so whether 9.4.10 has
picked up the 9.5.6 answers is not recorded here.

Headroom with the 9.4.10 stack running the suite: 6.2 GiB RAM used of 15, 42 GiB disk free.

## Gates

`make versions`: GO. `make dod` on the pin commit (before this file and the changelog entry were added), against the 9.4.10 stack: **NO-GO**, two
criteria, neither touching the version move:

| Criterion | Result | Cause |
| :--- | :--- | :--- |
| `unit_green` | NO-GO | 3531 passed, 1 skipped in a no-skip suite: the IPv6 test in `test_observability.py`, IPv6 unavailable on the session VM |
| `matrix_green` | NO-GO | nox sessions 3.11, 3.12, 3.13 passed; 3.14 failed, interpreter not installed on the VM |
| `integration_green` | GO | 749 passed, 19 skipped (9.4.10 stack) |
| `benchmark_green` | GO | 14 passed, 0 skipped |
| every other criterion | GO | `changelog_entry`, `versions_consistent`, `vocabulary_conformant`, `sast_clean`, `types_clean`, `hygiene_hooks`, `audit_clean`, `docs_strict` |

These are the same environmental pair recorded for the 9.4.9 / 9.5.6 and 9.4.8 / 9.5.5 moves; they
need a host with IPv6 and Python 3.14, which the CI matrix provides. `audit_clean` is GO this
time without touching the venv.
