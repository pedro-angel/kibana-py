# Evidence — moving the 9.5 pin to Kibana 9.5.8

**Date:** 2026-12-16
**Machine:** Claude Code cloud session VM (scheduled owner check), x86_64, Docker from the session
image, the repo's `.venv` from `make setup`.
**Commit under test:** the pin commit `3c7ff60` on `claude/project-thread-reyi4t`.

## Why

```text
$ python3 scripts/checks/supported-versions.py --latest
Kibana support currency (source: kibana/_compat.py)
  CURRENT  9.6: 9.6.0 is the latest patch
  DRIFT    9.5: pinned 9.5.7, latest released 9.5.8
```

The set of lines does not change, so this is the patch procedure in
`docs/source/development/version-support.md`: no support decision, but a live run. The 9.6 pin
(9.6.0) does not move; it is run by the Definition-of-Done gate on this branch, against a 9.6.0
stack, and its result is in the gate's verdict on the pull request.

## Method

```bash
ES_LOCAL_VERSION=9.5.8 ./scripts/ci-stack-up.sh
export ES_LOCAL_API_KEY=...   # minted per cloud-environment.md
make test-integration-ci      # -m "not flaky", -p no:randomly, --timeout=180
```

`/api/status` reported `9.5.8` before the run. The 9.5.7 images were removed first, and the
9.5.8 images were not in the session snapshot, so the stack-up time includes the pull.

## Result

| Pin | Stack up | Passed | Failed | Errors | Skipped | Wall |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| 9.5.8 | 73s | 781 | 0 | 0 | 69 | 22m48s |

The run is on the pin commit, with no change to the client or to the tests: this move found no
divergence.

The 69 skips are the expected set for a 9.5 server on a cloud session:

- 51 tests of 9.6-only APIs, skipped because 9.5 does not route them (Alerting v2, case
  attachments and field definitions, data views v2, Discover sessions, links, markdowns, and the
  other 9.6-only methods gated through `CAPABILITIES`);
- 10 OTLP tests with no endpoint configured;
- 4 tests that need a live LLM backend;
- the three ELSER tests (`test_security_ai_assistant_integration.py:342` and `:398`,
  `test_streams_integration.py:327`; Elasticsearch rejects the session proxy CA);
- 1 agent-builder test whose technical-preview plugins API is feature-flag gated
  (`test_agent_builder_integration.py:492`).

Headroom with the 9.5.8 stack running the suite: 5 GiB RAM used of 15, 51 GiB disk free.

## Both pins, from the 0.10.1 release gate

Added 2026-12-24. The run above covers only the pin that moved. The
[release run of 0.10.1](https://github.com/pedro-angel/kibana-py/actions/runs/50455823938)
(2026-12-19), the first release with this pin, ran the same selection
(`make test-integration-ci`) against both, on GitHub's runners:

| Pin | Passed | Failed | Errors | Skipped | Wall |
| :--- | ---: | ---: | ---: | ---: | ---: |
| 9.6.0 | 836 | 0 | 0 | 14 | 24m24s |
| 9.5.8 | 794 | 0 | 0 | 56 | 22m26s |
