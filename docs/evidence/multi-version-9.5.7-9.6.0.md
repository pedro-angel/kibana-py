# Evidence — adding Kibana 9.6, dropping 9.4 (pins 9.6.0 and 9.5.7)

**Date:** 2026-12-09
**Machine:** Claude Code cloud session VM (scheduled owner check), x86_64, 4 vCPU, 15 GiB RAM,
Docker from the session image, the repo's `.venv` from `make setup`.
**Commit under test:** `c20a5cc` on `claude/admiring-lovelace-pjbzzo` for the final runs;
`e776434` (`main`) for the first probe.

## Why

```text
$ python3 scripts/checks/supported-versions.py --latest
Kibana support currency (source: kibana/_compat.py)
  CURRENT  9.5: 9.5.7 is the latest patch
  CURRENT  9.4: 9.4.10 is the latest patch
  NEW LINE 9.6 released and not in the supported set.
           Adding it requires re-deciding the OLDEST supported line —
           see docs/source/development/version-support.md.
```

The registry lists 9.6.0 and no later 9.6 patch. This is the new-line procedure in
`docs/source/development/version-support.md`: a support decision, a live probe of the new
pin, and a live run on both pins of the new set.

## Method

```bash
ES_LOCAL_VERSION=<pin> ./scripts/ci-stack-up.sh
export ES_LOCAL_API_KEY=...   # minted per cloud-environment.md
python -m pytest tests/integration/ -q -p no:randomly -p no:cacheprovider \
  -o addopts="" -m "not flaky" --timeout=180 --timeout-method=signal -ra
```

Between pins the stack was taken down with its volumes (`docker compose down -v`).
`/api/status` reported the pin before each run. The 9.6.0 images were not in the session
snapshot, so the first 9.6.0 stack-up (87s) includes the pull.

## Probe: `main` unchanged, against 9.6.0

768 collected: **737 passed, 10 failed, 21 skipped**, 21m49s. The ten failures have three
causes.

### 1. Significant-events query routes left the public Streams API (8 failures)

| Test | Failure |
| :--- | :--- |
| `test_version_compat_integration.py::TestServerVersion::test_the_live_stack_is_a_supported_version` | 9.6.0 not in the set |
| `test_streams_integration.py::TestStreamsLifecycle::test_upsert_wired_child_stream` | 400 `Excess keys are not allowed` (`queries`) |
| `test_version_compat_integration.py::TestStreamUpsertBody` (2 tests) | same 400 |
| `test_streams_integration.py::TestStreamsQueries::test_significant_events_read_and_preview` | 404 from `upsert_query` |
| `test_streams_integration.py::TestStreamsQueries::test_generate_significant_events_requires_ai_connector` | 404 |
| `test_streams_integration.py::TestAsyncStreams::test_async_list_fork_query_delete` | 404 from `upsert_query` |
| `test_version_compat_integration.py::TestSignificantEventsEnvelope::test_both_spellings_are_present_and_agree` | 404 from `upsert_query` |

The first four are what an undeclared line looks like: the client fails open on a server
outside the set, so it sent `queries` (the 9.4 body) and called the two endpoints 9.5
removed. Declaring 9.6 with the existing three `CAPABILITIES` rows fixed those and left three
failures, all `404` from `PUT /api/streams/{name}/queries/{id}`.

Measured directly on 9.6.0, with `observability:streamsEnableSignificantEvents` on and the
stream present (`GET /api/streams/logs.ecs/attachments` → 200 on the same stream):

| Request | 9.5.7 | 9.6.0 |
| :--- | :--- | :--- |
| `GET /api/streams/{name}/queries` | 200 | 404 |
| `PUT /api/streams/{name}/queries/{id}` | 200 | 404 |
| `GET /api/streams/{name}/significant_events?from&to&bucketSize` | 200 | 404 |

The route tables compiled into the 9.6.0 image (`@kbn/streams-plugin`,
`@kbn/significant-events-plugin`) list no `/api/streams/{name}/queries*` and no
`/api/streams/{name}/significant_events*` route. What they list instead is internal:
`/internal/streams/_queries`, `/internal/streams/queries/_bulk_delete`,
`/internal/streams/{sourceId}/queries/_generate`, `/internal/significant_events/events` and
others. So `.../queries/_bulk` and `DELETE .../queries/{id}` are gated on the route table
and the sibling 404s, not on a call of their own.

**Absorbed by:** five `CAPABILITIES` rows, `("9.4", "9.5")`, and `_require_capability()` in
`get_queries`, `bulk_queries`, `upsert_query`, `delete_query` and
`get_significant_events`, in both client trees.

### 2. Visualizations `fields` encoding (1 failure)

`test_visualizations_integration.py::TestVisualizationsSearchIntegration::test_fields_param_accepted_when_no_results`
— 400 `Invalid input: expected array, received string`.

`GET /api/visualizations?query=<no match>&...`:

| Query string | 9.5.7 | 9.6.0 |
| :--- | :--- | :--- |
| `fields=title` | 400 `could not parse array value from json input` | 400 `expected array, received string` |
| `fields=["title"]` (URL-encoded; what the client sent) | 200 | 400 `expected array, received string` |
| `fields=title&fields=description` | 200 | 200 |
| `fields=title&fields=title` | 200 | 200 |
| `fields[]=title`, `fields[0]=title` | not measured | 400 `Unrecognized key` |
| `search_fields=...`, any of the first four spellings | 500 (JSON string and repeated keys measured) | 500 |

One spelling is accepted by both lines, so this needs no version check.

Accepted is not the same as working. With one matching visualization on 9.6.0, through the
client after the change: `get_all(query=<title>*)` → 200, total 1; with `fields=["title"]`
or `fields=["title", "description"]` → 500; with `search_fields=["title"]` → 500. That is
the server-side bug first recorded on 9.4.3. The matching case was not measured on 9.5.7.

**Absorbed by:** `_string_array()` returns the values for repeated keys and doubles a lone
value. `search_fields` uses the same encoding; it is a server-side 500 on both lines either
way, as it was on 9.4.

### 3. Synthetics param update echo (1 failure)

`test_synthetics_integration.py::TestSyntheticsParamsLive::test_param_lifecycle` asserted
that the `PUT` response echoes the *previous* `value`, a quirk recorded on 9.4.3. On 9.6.0
the response carries the new value. The write itself behaves the same on both lines.

**Absorbed by:** the test accepts either echo (the read-back that proves the write is
unchanged), and the `update_param` docstring states the difference. No client change.

## Result: the change, on both pins

| Pin | Stack up | Collected | Passed | Failed | Errors | Skipped | Wall |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 9.6.0 | 63s | 771 | 753 | 0 | 0 | 18 | 21m17s |
| 9.5.7 | 52s | 771 | 753 | 0 | 0 | 18 | 21m50s |

771 is 768 plus one new test (`test_query_routes_match_the_capability_table`) and two more
parameters on the `fields` test.

The 18 skips are the same set on both pins: three ELSER tests (Elasticsearch rejects the
session proxy CA), ten OTLP tests with no endpoint configured, three tests with no LLM
backend or connector, and two agent-builder tests whose backing index or feature flag is
absent on a fresh stack.
`TestRemovedCapabilities::test_the_error_names_where_the_capability_does_exist` no longer
skips on either pin: 9.4 was the only line that routed the endpoint.

What the suite does **not** show, on either pin:

- The significant-events CRUD test (`test_query_crud_and_bulk`) needs ELSER and skipped on
  both pins, as in every earlier cloud-session run. On 9.5.7 the routes were exercised by
  `test_significant_events_read_and_preview`, `test_query_routes_match_the_capability_table`
  and the async test (`upsert_query`, `get_queries`, `get_significant_events`);
  `bulk_queries` and `delete_query` were not called on 9.5.7 in this run.
- New public routes in 9.6.0 that the client has no method for. The 9.6.0 Streams route table
  lists `GET /api/streams/_status`, `GET /api/streams/{name}/_doc_counts`,
  `POST /api/streams/{name}/processing/_simulate` and
  `POST /api/streams/{name}/processing/_suggestions`, which the client does not cover. Other
  namespaces were not diffed. The suite only detects what changed under existing methods.
- Kibana 9.4. No 9.4 stack was run; the claim that 9.4 behaves as before rests on the code
  path (an off-set line is never refused, and the `queries` default is still sent to it) and
  on unit tests, not on a live run.

Headroom with the 9.6.0 stack up after its suite run: 5 GiB RAM used of 15, 47 GiB disk free
with the images of three versions cached (9.4.10, 9.5.7, 9.6.0).
