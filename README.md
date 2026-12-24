# Kibana Python Client

[![Documentation Status](https://readthedocs.org/projects/kibana-py/badge/?version=latest)](https://kibana-py.readthedocs.io/en/latest/?badge=latest)
[![Documentation Build](https://github.com/pedro-angel/kibana-py/workflows/Documentation/badge.svg)](https://github.com/pedro-angel/kibana-py/actions/workflows/docs.yml)
[![PyPI version](https://img.shields.io/pypi/v/kibana-py.svg)](https://pypi.org/project/kibana-py/)
[![PyPI downloads](https://img.shields.io/pypi/dm/kibana-py.svg)](https://pypi.org/project/kibana-py/)
[![Python Version](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)

> **Disclaimer:** This is an independent, community-driven project and is **not** officially affiliated with, endorsed by, or supported by Elastic N.V. or any of its subsidiaries. "Kibana" and "Elasticsearch" are trademarks of Elastic N.V. This project is provided "as is", without warranty of any kind. Use it at your own risk. See the [Disclaimer](#disclaimer) section and the [LICENSE](LICENSE) for full details.

A Python client library for the Kibana REST API, covering the platform, Fleet, and Security Solution APIs — 45 namespaces, 726 endpoints, sync and async. New coverage goes first to what a free **Basic** license can use; see [API Coverage](#api-coverage) for what is not covered yet. Built following the design patterns of the [elasticsearch-py](https://github.com/elastic/elasticsearch-py) client, and verified live against **Kibana 9.6.0 and 9.5.9** — see [Version support](#version-support).

Headline feature: first-class support for the **new Kibana Dashboards HTTP API** (`client.dashboards`, generally available since Kibana 9.5) and its sibling **Visualizations HTTP API** (`client.visualizations`) — manage dashboards and Lens visualizations through a real, documented data model instead of opaque saved objects.

## 📚 Documentation

**[Read the full documentation on ReadTheDocs →](https://kibana-py.readthedocs.io/)**

- [Installation Guide](https://kibana-py.readthedocs.io/en/latest/installation.html)
- [Quick Start Guide](https://kibana-py.readthedocs.io/en/latest/quickstart.html)
- [User Guide](https://kibana-py.readthedocs.io/en/latest/user-guide/index.html)
- [API Reference](https://kibana-py.readthedocs.io/en/latest/api-reference/index.html)
- [Examples](https://kibana-py.readthedocs.io/en/latest/examples/index.html)

## Features

- **Broad API coverage**: 45 namespaces, 726 endpoints spanning the Kibana platform, Fleet, and Security Solution REST APIs, every one live-tested against a real Kibana. Not every endpoint in Kibana's OpenAPI spec is covered; [API Coverage](#api-coverage) gives the size of the gap and the priority
- **Two Kibana lines, one contract**: the same code runs on Kibana 9.6.x and 9.5.x. Where the server renamed a response between lines, the client carries both names; where an endpoint was removed, it says so instead of returning a bare 404. See [Version support](#version-support)
- **Fleet & Security Solution**: full clients for Fleet (agents, policies, integrations/EPM, outputs, enrollment) and Security Solution (detection engine, exceptions, value lists, timelines, endpoint response actions, entity analytics, osquery, AI assistant, attack discovery)
- **New Dashboards & Visualizations APIs**: first-class clients for the Dashboards and Lens Visualizations HTTP APIs, added in Kibana 9.4 and generally available since 9.5
- **Dual API support**: synchronous (`Kibana`) and asynchronous (`AsyncKibana`) clients with full method parity
- **NDJSON & multipart**: saved-object export (`application/x-ndjson`) parsing and multipart/form-data uploads (saved-object import, APM source maps)
- **Type safety**: comprehensive type hints throughout, `py.typed` marker (PEP 561)
- **Reliable transport**: built on elastic-transport for connection pooling, retries, and node management; SSL/TLS options (`verify_certs`, `ca_certs`, client certs, custom contexts) fully honored
- **Flexible authentication**: API keys, basic auth, and bearer tokens
- **Space support**: multi-tenancy with Kibana Spaces — space-scoped clients and per-call `space_id`
- **Comprehensive error handling**: specific exception types per HTTP status, carrying Kibana's detailed error message
- **Observability**: built-in OpenTelemetry support for distributed tracing

## Installation

```bash
pip install kibana-py
```

**Requires Python 3.11+.**

**Optional dependencies:**
- `kibana-py[async]` - Async client support
- `kibana-py[observability]` - OpenTelemetry tracing support

For detailed installation instructions, see the [Installation Guide](https://kibana-py.readthedocs.io/en/latest/installation.html).

## Quick Start

### Dashboards (HTTP API, generally available since Kibana 9.5)

```python
from kibana import Kibana

client = Kibana(
    "http://localhost:5601",
    basic_auth=("elastic", "password"),
)

# Create a dashboard with a markdown panel and a relative time range
dashboard = client.dashboards.create(
    title="Service health",
    description="Ops overview",
    time_range={"from": "now-24h", "to": "now"},
    panels=[
        {
            "type": "markdown",
            "grid": {"x": 0, "y": 0, "w": 48, "h": 6},
            "config": {"content": "## Runbook links"},
        }
    ],
)
dashboard_id = dashboard.body["id"]

# Search dashboards, then fetch the full panel layout of one
results = client.dashboards.get_all(query="service*", per_page=10)
print(f"Found {results.body['total']} dashboards")

full = client.dashboards.get(id=dashboard_id)
print(full.body["data"]["title"])

# Clean up
client.dashboards.delete(id=dashboard_id)
client.close()
```

### Connectors

```python
from kibana import Kibana

with Kibana("http://localhost:5601", basic_auth=("elastic", "password")) as client:
    connector = client.connectors.create(
        name="My Webhook",
        connector_type_id=".webhook",
        config={"url": "https://example.com/webhook"},
    )
    print(f"Created connector: {connector.body['id']}")
```

> **Deprecation note:** the connectors namespace was previously exposed as `client.actions`. `client.actions` still works as a deprecated alias of `client.connectors` and will be removed in a future release — new code should use `client.connectors`.

### Async Client

```python
import asyncio
from kibana import AsyncKibana

async def main():
    async with AsyncKibana(
        "http://localhost:5601",
        basic_auth=("elastic", "password")
    ) as client:
        status = await client.status.get_status()
        print(status.body["status"]["overall"]["level"])

asyncio.run(main())
```

For more examples and detailed usage, see:
- [Quick Start Guide](https://kibana-py.readthedocs.io/en/latest/quickstart.html)
- [User Guide](https://kibana-py.readthedocs.io/en/latest/user-guide/index.html)
- [Examples](https://kibana-py.readthedocs.io/en/latest/examples/index.html)

## API Coverage

45 namespaces and 726 endpoints across the Kibana platform, Fleet, and Security Solution REST APIs, with identical sync and async surfaces, live-tested on every [supported version](#version-support).

This is not every endpoint Kibana publishes. Compared with the Kibana 9.6.0 OpenAPI spec, about 55 operations are not covered yet. Most of them need a paid license (Agent Builder, Workflows, Attack Discovery, SLO snapshots) or are not routed on a self-managed Basic stack (context engine, profiling, Fleet agentless and cloud onboarding); the rest are the experimental Fleet managed integrations and a few setup routes. Coverage is extended first for APIs that work on a free Basic license. APIs that need a paid subscription (for example SLOs, Workflows, Agent Builder, Attack Discovery) or that exist only on Elastic Cloud are lower priority; the client methods that already exist for them stay.

### Platform (30 namespaces, 367 endpoints)

| Client namespace | Kibana API | Endpoints | Status |
|---|---|---|---|
| `client.dashboards` | Dashboards HTTP API | 5 | GA |
| `client.visualizations` | Visualizations (Lens) HTTP API | 5 | GA |
| `client.agent_builder` | Agent Builder (agents, tools, converse, MCP, A2A) | 37 | GA¹ |
| `client.alerting` | Alerting (`alerting.rule.*`, `alerting.backfill.*`, health, rule types, alert snooze, query inspector) | 24 | GA |
| `client.alerting_v2` | Alerting v2 (ES\|QL rules, action policies, alert actions, execution history; Kibana 9.6+) | 50 | GA⁴ |
| `client.apm` | APM (agent configuration, agent keys, annotations, source maps) | 14 | GA |
| `client.cases` | Cases (cases, comments, files, configuration, activity, attachments, field definitions, templates) | 40 | GA¹ |
| `client.connectors` | Connectors (formerly "actions"; `client.actions` is a deprecated alias) | 9 | GA |
| `client.data_views` | Data views (fields, runtime fields, default, swap references) | 15 | GA |
| `client.data_views_v2` | Data views v2 (Kibana 9.6+) | 5 | GA |
| `client.discover_sessions` | Discover sessions (Kibana 9.6+) | 5 | GA |
| `client.links` | Links library items (Kibana 9.6+) | 5 | Experimental |
| `client.logstash` | Logstash centralized pipeline management | 4 | Tech preview |
| `client.maintenance_windows` | Maintenance windows | 7 | GA |
| `client.markdowns` | Markdown library items (Kibana 9.6+) | 5 | Experimental |
| `client.ml` | Machine learning saved objects (sync, space assignment) | 3 | GA |
| `client.observability_ai_assistant` | Observability AI Assistant chat completion | 1 | Tech preview |
| `client.saved_objects` | Saved objects (export/import + deprecated CRUD²) | 16 | GA² |
| `client.security` | Security (roles, sessions) | 7 | GA |
| `client.short_urls` | Short URLs | 4 | Tech preview |
| `client.slos` | SLOs (service level objectives) | 13 | GA |
| `client.spaces` | Spaces (CRUD, copy/share saved objects between spaces) | 10 | GA |
| `client.status` | Status, stats, and features | 3 | GA¹ |
| `client.streams` | Streams (wired streams, significant events, content packs) | 25 | Experimental |
| `client.synthetics` | Synthetics (monitors, private locations, parameters, test-now, bulk create and update) | 20 | GA |
| `client.tags` | Tags (Kibana 9.5+) | 5 | Experimental |
| `client.task_manager` | Task Manager health | 1 | GA |
| `client.upgrade_assistant` | Upgrade Assistant readiness | 1 | Tech preview |
| `client.uptime` | Uptime settings | 2 | GA |
| `client.workflows` | Workflows (definitions, executions, logs) | 26 | GA |

### Fleet (6 namespaces, 148 endpoints)

| Client namespace | Kibana API | Endpoints | Status |
|---|---|---|---|
| `client.fleet` | Fleet setup, settings, space settings, health check, permissions, data stream data | 8 | GA |
| `client.fleet_agents` | Elastic Agents (list, actions, bulk actions, status, uploads, tags, restart, collectors) | 37 | GA |
| `client.fleet_policies` | Agent policies, package policies, agentless policies | 23 | GA |
| `client.fleet_epm` | Elastic Package Manager (integrations, installs, assets, custom integrations, namespace customization) | 38 | GA |
| `client.fleet_outputs` | Outputs, Fleet Server hosts, proxies, download sources, cloud connectors | 29 | GA |
| `client.fleet_enrollment` | Enrollment keys (incl. bulk delete), service/logstash tokens, uninstall tokens (incl. rotation), signing, kubernetes | 13 | GA |

### Security Solution (9 namespaces, 211 endpoints)

| Client namespace | Kibana API | Endpoints | Status |
|---|---|---|---|
| `client.detection_engine` | Detection rules, alerts (signals), prepackaged rules, migrations | 25 | GA |
| `client.exception_lists` | Exception lists & items, shared/rule exceptions, endpoint exceptions | 22 | GA |
| `client.lists` | Value lists & items (index, import/export) | 18 | GA |
| `client.timeline` | Timelines, notes, pinned events, drafts, import/export | 17 | GA |
| `client.endpoint` | Endpoint metadata, response actions, scripts library | 29 | GA |
| `client.entity_analytics` | Asset criticality, risk score, entity store, monitoring, watchlists, history snapshots³ | 45 | GA³ |
| `client.osquery` | Osquery packs, saved queries, live queries, history, scheduled results | 21 | GA |
| `client.security_ai_assistant` | AI Assistant conversations, prompts, knowledge base, chat complete | 21 | GA |
| `client.attack_discovery` | AI attack discoveries, generations, schedules | 13 | Tech preview |

¹ Some endpoints in this namespace are experimental or technical preview in Kibana 9.6 (for example Agent Builder consumption, skills and plugins; cases attachments, field definitions and templates; `status.get_features()`).

² Most single-object and bulk saved-object CRUD endpoints are deprecated by Kibana (still in 9.6) in favor of the type-specific APIs (dashboards, data views, ...) and the export/import APIs; the client methods carry deprecation notes with replacements.

³ Entity analytics spans several maturity levels in Kibana 9.6: asset-criticality and privileged-user monitoring endpoints are deprecated, watchlists are technical preview, and the risk-score engine and entity store are GA. Method docstrings note the per-endpoint state and any live-server behavior that differs from the OpenAPI spec.

⁴ Alerting v2 action policy writes (create, update, put, enable and bulk enable) need an Enterprise license; every other Alerting v2 endpoint, action policy reads and maintenance included, works on Basic.

For detailed API documentation, see the [API Reference](https://kibana-py.readthedocs.io/en/latest/api-reference/index.html).

## Health Checks & Readiness Probes

Use the **Status API** to build health check endpoints for Kubernetes liveness/readiness probes or load-balancer health checks:

```python
from kibana import Kibana

client = Kibana("http://localhost:5601", api_key="...")

# Simple health check
def is_kibana_ready() -> bool:
    """Return True if Kibana is green/ready."""
    try:
        status = client.status.get_status()
        return status.body["status"]["overall"]["level"] == "available"
    except Exception:
        return False

# Kubernetes-style probe endpoint (Flask example)
@app.route("/healthz")
def healthz():
    if is_kibana_ready():
        return {"status": "ok"}, 200
    return {"status": "unavailable"}, 503
```

## Authentication

The client supports multiple authentication methods:

```python
# API Key
client = Kibana("http://localhost:5601", api_key="your_api_key")

# Basic Auth
client = Kibana("http://localhost:5601", basic_auth=("username", "password"))

# Bearer Token
client = Kibana("http://localhost:5601", bearer_auth="your_token")
```

For more details, see the [Authentication Guide](https://kibana-py.readthedocs.io/en/latest/user-guide/authentication.html).

## Examples

The [examples/](examples/) directory contains a runnable `<namespace>_management.py` walkthrough for every namespace — dashboards, visualizations, alerting, cases, connectors, streams, workflows, agent builder, and the rest — plus quick-start, async, and error-handling examples. See [examples/README.md](examples/README.md) for the full catalog.

See the [Examples Documentation](https://kibana-py.readthedocs.io/en/latest/examples/index.html) for detailed explanations.

## Development

Contributions are welcome! See the [Contributing Guide](https://kibana-py.readthedocs.io/en/latest/development/contributing.html) for details on:

- Setting up your development environment
- Running tests
- Code style and quality standards
- Submitting pull requests

For more information, see the [Development Documentation](https://kibana-py.readthedocs.io/en/latest/development/index.html).

## Requirements

- Python 3.11+
- Kibana — see [Version support](#version-support) below
- elastic-transport >= 9.1.0

## Version support

The client targets the **two most recent Kibana minor lines, at the latest patch of
each**, and is tested live against both. Older patches of a supported line are expected
to work but are not tested.

| Kibana line | Tested patch | Status |
| :--- | :--- | :--- |
| 9.6.x | 9.6.0 | Supported; the release gate blocks on it |
| 9.5.x | 9.5.9 | Supported; the release gate blocks on it |

Kibana 9.4 left the supported set on 2026-12-09, when 9.6 joined it. Nothing was
removed and no version gate changed for a 9.4 server, but 9.4 is no longer tested, and
`is_supported("9.4.10")` is now `False`. One request did change for every server, 9.4
included: the `fields` encoding described below, which was not run against 9.4.

Kibana 9.6 took the significant-events query routes off the public Streams API. Five
`client.streams` methods that work on 9.5 are refused on 9.6; see
[Capabilities that exist on only one line](#capabilities-that-exist-on-only-one-line).
Details in the [CHANGELOG](CHANGELOG.md) and the evidence file linked below.

Supported and release-gated are the same list, by construction: the set is declared once
in `kibana/_compat.py`, and both the `integration-probe` workflow and the release gate
build their matrix from it. A line the gate does not run is not a line the README can
claim.

### One contract across both lines

Kibana changes API shapes between minor lines. The client absorbs those changes so the
same code runs on both, and it does so **additively** — it never removes, renames, or
overwrites what the server sent:

- **`dashboards.get_all()`** — 9.5 rewrapped the search envelope (9.6 keeps the 9.5
  shape). The response carries both spellings: `body["dashboards"]` / `body["page"]` /
  `body["total"]` (the 9.4 names) and `body["data"]` / `body["meta"]` (the 9.5 names).
  The list is the same object under either name.
- **`visualizations.get_all(fields=...)`** — the lines disagree about how an array may be
  spelled in the query string: 9.6 rejects the JSON-array string that 9.5 accepts, and
  both reject a single bare value. The client sends repeated keys
  (`fields=title&fields=description`), which both accept, and sends a lone field twice so
  it still arrives as an array. Callers pass a string or a list, as before.
- **`streams.upsert()`** — the one request body in the client that varies by server
  version. 9.4 **requires** a `queries` field in the stream body; 9.5 and 9.6 **reject**
  it as an excess key. The client supplies the field only when the server is known to be
  9.4 and omits it otherwise, including on a line newer than the supported set or a server
  whose version it cannot read, so an upsert that does not mention queries succeeds on
  every supported line. Against a 9.4 server whose version cannot be read, or a line older
  than 9.4, pass `queries=[]` explicitly.
  Passing `queries` explicitly against 9.5 or 9.6 raises rather than silently dropping
  your input.
- **`streams.get_significant_events()`** — where the route exists (9.5), the response
  carries both the 9.4 name `significant_events` and the 9.5 name `queries`.

### Capabilities that exist on only one line

Kibana has been moving significant events off the public Streams API, onto an internal,
unversioned surface this client deliberately does not call. 9.5 removed generation and
preview and stopped accepting the `queries` field described above; 9.6 removed the query
routes and the read. Using any of these where it no longer exists raises
`KibanaVersionError` **before any request is sent**, rather than returning a `404` that
reads like a missing stream or a `400` about a field you did not know was contested:

| Capability | Available on | Supported line that has it |
| :--- | :--- | :--- |
| `streams.get_queries()` | 9.4.x, 9.5.x | 9.5.x |
| `streams.bulk_queries()` | 9.4.x, 9.5.x | 9.5.x |
| `streams.upsert_query()` | 9.4.x, 9.5.x | 9.5.x |
| `streams.delete_query()` | 9.4.x, 9.5.x | 9.5.x |
| `streams.get_significant_events()` | 9.4.x, 9.5.x | 9.5.x |
| `alerting_v2.*` (every method) | 9.6.x | 9.6.x |
| `data_views_v2.*` (every method) | 9.6.x | 9.6.x |
| `discover_sessions.*` (every method) | 9.6.x | 9.6.x |
| `links.*` (every method) | 9.6.x | 9.6.x |
| `markdowns.*` (every method) | 9.6.x | 9.6.x |
| `cases` attachment methods (`*_attachment*`) | 9.6.x | 9.6.x |
| `cases` field definition methods (`*_field_definition*`) | 9.6.x | 9.6.x |
| `fleet.get_data_streams_data()` | 9.6.x | 9.6.x |
| `fleet_agents.restart()`, `fleet_agents.bulk_restart()` | 9.6.x | 9.6.x |
| `fleet_enrollment.rotate_uninstall_token()` | 9.6.x | 9.6.x |
| `synthetics.bulk_create_monitors()` (`bulk_update_monitors()` works on 9.5 too) | 9.6.x | 9.6.x |
| `entity_analytics.enable_entity_store_history_snapshot()`, `entity_analytics.disable_entity_store_history_snapshot()` | 9.6.x | 9.6.x |
| `streams.generate_significant_events()` | 9.4.x | none |
| `streams.preview_significant_events()` | 9.4.x | none |
| `streams.upsert(queries=...)` | 9.4.x | none |

The last three exist on no supported line and are **deprecated**: each use emits a
`DeprecationWarning`, and they will be removed in a future release. Until then they still
work against a 9.4 server, because the client does not refuse a server outside the
supported set (see below).

Kibana 9.6 also *added* APIs that 9.5 does not route. Their methods are refused on 9.5
the same way, before any request is sent.

### Asking the client what it is talking to

```python
from kibana import Kibana, is_supported, SUPPORTED_VERSIONS

client = Kibana("http://localhost:5601", api_key="...")

client.server_version()              # '9.6.0' — one lazy request, cached
is_supported(client.server_version())  # True
SUPPORTED_VERSIONS                   # (('9.6', '9.6.0'), ('9.5', '9.5.9'))
```

`await client.server_version()` on the async client. Nothing queries `/api/status` until
something asks, and the answer is resolved once per client.

The client does not refuse to talk to an unsupported Kibana. It has measured nothing
about one, so it makes no claim: calls behave exactly as they would without any of this.

### Moving the set forward

The policy, the procedure, the criteria for dropping the oldest line, and the dated
record of every decision are in
[Kibana version support](https://kibana-py.readthedocs.io/en/latest/development/version-support.html)
(`docs/source/development/version-support.md`). `make versions` checks that every version
statement in the repository agrees with the one source, and
`python3 scripts/checks/supported-versions.py --latest` asks the Elastic registry whether
the pins are still the newest patches.

Measurements, method, and the full per-version diff for the move to 9.6:
[`docs/evidence/multi-version-9.5.7-9.6.0.md`](docs/evidence/multi-version-9.5.7-9.6.0.md).
Earlier moves: [`docs/evidence/multi-version-9.4.7-9.5.4.md`](docs/evidence/multi-version-9.4.7-9.5.4.md),
and the move that introduced the two-line contract in
[`docs/evidence/multi-version-9.4.5-9.5.2.md`](docs/evidence/multi-version-9.4.5-9.5.2.md).

## Resources

- **[Documentation](https://kibana-py.readthedocs.io/)** - Complete documentation on ReadTheDocs
- **[Examples](examples/)** - Working code examples
- **[Contributing](CONTRIBUTING.md)** - Contribution guidelines
- **[Maintainers](MAINTAINERS.md)** - Maintainer ownership and release responsibilities
- **[Code of Conduct](CODE_OF_CONDUCT.md)** - Community participation standards
- **[Changelog](CHANGELOG.md)** - Release history
- **[Issue Tracker](https://github.com/pedro-angel/kibana-py/issues)** - Report bugs or request features
- **[Kibana API Docs](https://www.elastic.co/docs/api/doc/kibana/)** - Official Kibana API documentation

## Disclaimer

This project is an independent, community-driven open-source effort. It is **not** officially affiliated with, endorsed by, sponsored by, or supported by [Elastic N.V.](https://www.elastic.co/) or any of its subsidiaries. "Kibana", "Elasticsearch", and "Elastic" are trademarks or registered trademarks of Elastic N.V.

This software is provided **"as is"**, without warranty of any kind, express or implied, including but not limited to the warranties of merchantability, fitness for a particular purpose, and noninfringement. In no event shall the authors, contributors, or copyright holders be liable for any claim, damages, or other liability, whether in an action of contract, tort, or otherwise, arising from, out of, or in connection with the software or the use or other dealings in the software.

By using this library, you acknowledge that:

- The authors and contributors assume **no responsibility or liability** for any errors, issues, data loss, or damages resulting from the use of this software.
- You are solely responsible for evaluating the suitability of this software for your use case and for any consequences of its use.
- This project is not a substitute for Elastic's official tools, clients, or support channels.

For the complete license terms, see the [LICENSE](LICENSE) file.

## License

Apache License 2.0 - See [LICENSE](LICENSE) for details.
