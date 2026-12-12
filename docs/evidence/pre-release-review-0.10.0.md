# Evidence: pre-release review of the Kibana 9.6 coverage (before 0.10.0)

**Date:** 2026-12-12
**Machine:** Claude Code cloud session VM, x86_64, Docker from the session image, the
repo's `.venv`.
**Code reviewed:** `main` at `9feacbc` (PRs 166 to 171, everything since v0.9.0).

## Why

PRs 166 to 171 added about 115 Kibana 9.5/9.6 endpoints. Before the release, an
adversarial review (spec-compliance, then code-quality reviewers, one per area) checked
them against Kibana's published OpenAPI spec (`oas_docs/output/kibana.yaml` at tags
v9.6.0 and v9.5.7). Two kinds of claim could not be settled from the spec alone, because
the spec's version notes and the client's gates disagreed: which 9.6 methods a 9.5 server
routes, and which Alerting v2 action policy calls need an Enterprise license. Both were
measured.

## Which methods 9.5.7 routes

Stack: `ES_LOCAL_VERSION=9.5.7 ./scripts/ci-stack-up.sh` (trial license). Each request
was sent with curl as `elastic`; a route Kibana does not have answers the generic
`{"statusCode":404,"error":"Not Found","message":"Not Found"}`.

| Request | 9.5.7 answer | Client gate |
| :--- | :--- | :--- |
| `PUT /api/synthetics/monitors/_bulk_update` `{}` | 400 `[request body.updates]: expected value of type [array]` | was 9.6-only: **wrong** |
| `PUT .../_bulk_update` with an unknown id | 200 `{"result":[{"id":...,"updated":false,"error":"Monitor id ... not found!"}]}` | as above |
| `POST /api/synthetics/monitors/_bulk_create` | 404 route not found | 9.6-only, right |
| `POST /api/security/entity_store/update_api_key` | 200 `{"ok":true,"updated":[],"failed":[]}` | none, right |
| `PUT /api/security/entity_store/history_snapshot/enable` | 404 route not found | 9.6-only, right |
| `GET /api/cases/field_definitions?owner=cases` | 404 `Saved object [cases/field_definitions] not found` | 9.6-only, right |
| `GET /api/cases/templates` | 200 | none, right |
| `GET /api/cases/fields?owner=cases` | 200 | none, right |
| `GET /api/cases/x/attachments` | 404 route not found | 9.6-only, right |
| `POST /api/fleet/agents/bulk_restart` | 404 route not found | 9.6-only, right |
| `POST /api/fleet/agents/bulk_remove_collectors` `{"agents":""}` | 200 `{"actionId":...}` | none, right |
| `GET /api/fleet/data_streams/data` | 404 route not found | 9.6-only, right |
| `POST /api/fleet/uninstall_tokens/x/rotate` | 404 route not found | 9.6-only, right |

Three readings to keep:

1. The 9.6.0 spec marks the Synthetics bulk update "Added in 9.5.0", the 9.5.7 spec does
   not list it, and 9.5.7 routes it. The live answer wins; the gate now covers only the
   bulk create.
2. On 9.5.7, `GET /api/cases/field_definitions` is matched by `GET /api/cases/{caseId}`
   and answers a saved-object 404, not a route 404. Without the gate a 9.5 user would read
   it as a missing case. The gate stays.
3. An empty KQL string in `bulk_remove_collectors` selects every collector, as the spec
   says. The client keeps refusing an empty `agents`, so an unset variable cannot do that.

The changed integration files then ran against 9.5.7: 20 passed, 33 skipped (the 9.6-only
suites skip or assert the refusal).

## Which action policy calls need Enterprise (Basic 9.6.0)

A Basic stack cannot create an action policy, so the policy was created on the stack's
trial license, then `POST _license/start_basic?acknowledge=true` was sent and the client
polled `enable_action_policy` on an unknown id until it answered 403 (5 s). Then, against
the existing policy:

| Call | Basic 9.6.0 |
| :--- | :--- |
| `get_action_policy` | 200 |
| `update_action_policy`, `put_action_policy`, `enable_action_policy`, `bulk_enable_action_policies` | 403 `Action policies require an active enterprise license` |
| `disable_action_policy`, `bulk_disable_action_policies` | 200 |
| `snooze_action_policy`, `unsnooze_action_policy`, `bulk_snooze_action_policies`, `bulk_unsnooze_action_policies` | 200 |
| `update_action_policy_api_key`, `bulk_update_action_policies_api_key` | 200 |
| `bulk_delete_action_policies` | 200 |

This matches the note PR 171 added. With an unknown id, `bulk_enable_action_policies`
answers 200 with a per-item `ACTION_POLICY_NOT_FOUND` on Basic, so a Basic stack cannot
reach its 403 without a policy made under a higher license; the integration suite does not
test it for that reason.

A first attempt probed 5 s after `start_basic` without waiting for the 403: every call
answered 200, because Kibana had not yet picked up the new license. Probes of
license-dependent behavior must wait for a known-gated call to refuse first.

## Limits

- The release pipeline's integration gate runs on the stacks' trial license, so the
  Basic-only refusals above are not exercised in CI; this file is their record.
- 9.5.7 was measured with curl and with the changed integration files. The whole suite
  ran on both pins at `9feacbc` in the `integration-probe` workflow (run 48964660317,
  random order, 120 s per-test timeout, flaky tests included): 9.5.7 792 passed, 56
  skipped, 1 failed; 9.6.0 834 passed, 14 skipped, 1 failed. The one failure on each pin
  was `test_detection_engine_integration.py::TestDetectionEngineStatusEndpoints::test_install_prepackaged_rules_is_idempotent`
  hitting the 120 s timeout on a cold runner. That test predates this work and passed in
  the 0.9.0 release gate, which allows 180 s.
