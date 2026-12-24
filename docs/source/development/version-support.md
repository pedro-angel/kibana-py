# Kibana Version Support

This page is the maintenance framework for the versions of Kibana `kibana-py` supports:
the policy, the single place the set is declared, the procedure for moving it forward,
and the decision that procedure forces someone to make.

It exists because "support the latest two lines" is easy to write and easy to stop
doing. Kibana ships a minor line roughly every eight weeks. Without a procedure the
supported set becomes whatever it was when someone last looked, and the README slowly
turns into a claim nobody is testing.

## The policy

**The two most recent Kibana minor lines, at the latest patch of each.**

- Older patches of a supported line are expected to work. They are not tested, and the
  client does not claim them.
- A line is supported only if the release gate blocks on it. "Supported but not gated"
  is not a state this repository has — see [the gate](#the-gate) below.
- Support is never extended by inertia. When a new line appears, the oldest supported
  line is **re-decided**, and the verdict is recorded with a date.

## Where the set is declared

One place: `SUPPORTED_VERSIONS` in `kibana/_compat.py`.

```python
SUPPORTED_VERSIONS = (
    ("9.6", "9.6.0"),
    ("9.5", "9.5.9"),
)
```

Everything else that names a Kibana version is a **mirror**, and mirrors are never
authored by hand twice. They are handled in exactly one of two ways:

| Mirror | How it stays true |
| :--- | :--- |
| `.github/workflows/integration-probe.yml` matrix | **derived** — a `versions` job runs `supported-versions.py --matrix` |
| `.github/workflows/release.yml` gate matrix | **derived** — same |
| `elastic-start-local/.env.example` (`ES_LOCAL_VERSION`) | **checked** against the newest pin |
| `scripts/cloud-setup.sh` (pre-pull default) | **checked** against all pins, newest first |
| `README.md` "Version support" table | **checked** row by row |
| The sentence naming the tested pins in `README.md`, `docs/source/quickstart.md` and `examples/README.md` | **checked** |
| `docs/source/development/cloud-environment.md` env block | **checked** |

The set also ships in the wheel, because it answers a runtime question:

```python
>>> from kibana import Kibana, is_supported, SUPPORTED_VERSIONS
>>> client = Kibana("http://localhost:5601", api_key="...")
>>> client.server_version()
'9.6.0'
>>> is_supported(client.server_version())
True
>>> SUPPORTED_VERSIONS
(('9.6', '9.6.0'), ('9.5', '9.5.9'))
```

(async: `await client.server_version()`.)

## The gate

```bash
make versions
```

runs `scripts/checks/supported-versions.py`, which fails if any mirror disagrees with
the source, if a workflow has re-grown a hard-coded version, or if a supported line has
no dated support decision. It is a required Definition-of-Done criterion
(`versions_consistent` in `dod.config`) and runs in the `CI` workflow, so drift
cannot merge.

Two other modes:

```bash
python3 scripts/checks/supported-versions.py --matrix   # JSON pins, for CI
python3 scripts/checks/supported-versions.py --latest   # ask the registry what exists
```

`--latest` is the currency check. It queries the Elastic container registry — the same
place the stack images come from — rather than release notes, so a patch that exists is
detected the day it is published:

```text
Kibana support currency (source: kibana/_compat.py)
  CURRENT  9.6: 9.6.0 is the latest patch
  CURRENT  9.5: 9.5.9 is the latest patch
```

When the registry cannot be reached it prints `UNKNOWN ... currency NOT checked` and
says so explicitly. That is deliberate: a failed lookup reported as "up to date" is the
exact false green this framework exists to prevent.

## The procedure: a new Kibana line has appeared

```{mermaid}
flowchart TB
    detect["--latest reports a new line"] --> decide{"Should the OLDEST<br/>supported line stay?"}
    decide -->|"keep — record 'kept' + reason + date"| two["Set becomes: new line + previous newest<br/>oldest drops off"]
    decide -->|"drop deliberately — record why on this page"| two
    two --> probe["Bring the new pin up live.<br/>Run the integration suite against it."]
    probe --> diff{"Divergences?"}
    diff -->|none| declare
    diff -->|"response shape"| norm["Add an additive normalizer in _compat.py"]
    diff -->|"contested request field"| shapefix["Add a CAPABILITIES row for the field;<br/>send it only where it is accepted"]
    diff -->|"endpoint removed"| cap["Add a CAPABILITIES row + gate the method"]
    diff -->|"request encoding"| enc["Find the one spelling every line accepts"]
    enc --> declare
    norm --> declare
    shapefix --> declare
    cap --> declare
    declare["Update SUPPORTED_VERSIONS + SUPPORT_DECISIONS + TESTED_LINES"] --> gatecheck["make versions — fix every mirror it names"]
    gatecheck --> evidence["Run both pins live; commit the evidence artifact"]
    evidence --> dod["make dod → GO"]
```

Step by step:

1. **Detect.** `python3 scripts/checks/supported-versions.py --latest`, or the failure
   of that check in a scheduled run.
2. **Decide about the oldest line.** This is the step that must not be skipped; see
   [the decision](#the-decision-should-the-oldest-line-still-be-supported) below.
3. **Probe the new pin live.** Bring the stack up
   (`ES_LOCAL_VERSION=<pin> ./scripts/ci-stack-up.sh`) and run
   `tests/integration/`. Read the failures as findings about the *client*.
4. **Classify each divergence** by the three kinds in the diagram, and fix it with the
   matching mechanism. The design rationale for each is in
   `docs/superpowers/specs/2026-08-21-multi-version-support-design.md`.
5. **Declare** the new set in `SUPPORTED_VERSIONS`, with a `SUPPORT_DECISIONS` row for
   every line, and append a new line to `TESTED_LINES`.
6. **Run `make versions`** and fix each mirror it names. The CI matrixes need no edit.
7. **Battle-test the pins** by running the integration suite live, and commit the evidence
   file under `docs/evidence/`. When a new line joins, run every pin of the new set. When
   only a patch moves, run each pin that moved, and say in the file that the other pin did
   not move. The release gate runs every pin before anything is published.
8. **`make dod`** must report GO before the change is claimed done.

### Moving a patch forward within a supported line

Steps 1, 5, 6, 7, 8 only — a patch bump needs no support decision, but it does need a
live run. A patch is not "obviously safe": 9.5.1 → 9.5.2 is exactly the kind of hop
where a preview API changes shape.

Then **cut a patch release** of `kibana-py` with the new pins (see
`PUBLISHING_GUIDE.md`). The pins are data the package ships: `kibana.SUPPORTED_VERSIONS`
is what an installed client reports, and downstream projects read their own supported
set from it — `mcp-for-kibana` does, by design. Until a release carries the new pins,
those projects cannot move to them, however green `main` is. The 9.4.8 / 9.5.5 move sat
on `main` unreleased, which is why 0.6.1 exists.

The 2026-09-20 move to 9.4.7 / 9.5.4 is the worked example: it found four Fleet routes
that changed their answers on both lines at once, and the whole cost of absorbing them
fell on the suite and the docstrings rather than on the client. The measurements are in
`docs/evidence/multi-version-9.4.7-9.5.4.md`.

The 2026-12-09 move to 9.6.0 is the worked example of a **new line**: the suite, run
unchanged against 9.6.0, failed ten tests. Eight were one cause (9.6 was outside the
declared set, and five Streams routes it removed had no `CAPABILITIES` row yet), one was a
request encoding 9.6 stopped accepting, and one was a test asserting a server quirk 9.6
fixed. The measurements are in `docs/evidence/multi-version-9.5.7-9.6.0.md`.

## The decision: should the oldest line still be supported?

Adding a line is the moment to ask whether the oldest one still earns its place. The
answer is not automatically yes, and it is not automatically no — but it must be
**recorded**, because the failure mode this framework guards against is not a wrong
answer, it is nobody asking.

The gate enforces the asking. `SUPPORT_DECISIONS` must carry a row for every supported
line, and the *oldest* line's verdict must read `kept` rather than `added`. A verdict of
`kept` can only be written by someone who considered dropping it.

### Criteria

Weigh these; any one can carry the decision.

| Criterion | Drop the line when… |
| :--- | :--- |
| **Upstream maintenance** | Elastic no longer supports it. The client should not outlive the server's own support window. |
| **Divergence cost** | Keeping it forces a genuinely *branched* code path — different requests, different logic — rather than additive normalization. Forked paths are where multi-version clients rot. |
| **Blocked fixes** | A change the newer line needs cannot be made without breaking the older one. |
| **Demand** | Nobody is on it. Weakest criterion, and never sufficient alone: absence of reports is not absence of users. |
| **Gate cost** | The release gate has become slow or flaky enough on that line to be a tax on every release, and the cause is the line rather than the tests. |

Keeping a line is the default when none of these fires and the client's compatibility
layer for it stays additive.

### The record

| Date | Line | Verdict | Reason |
| :--- | :--- | :--- | :--- |
| 2026-08-21 | 9.5 | added | Newest released line. Joined at 9.5.2 once the two divergences from it — the dashboards search envelope and the significant-events rename — were absorbed and both lines ran green live. |
| 2026-08-21 | 9.4 | **kept** | Reviewed when 9.5 joined. Kept: it is the older of exactly two lines, so dropping it would leave the client single-version — the thing this framework exists to prevent — and none of the drop criteria fires. The cost of keeping it is bounded: the compatibility layer is version-free normalization plus two gated endpoints, not a forked code path. |
| 2026-12-09 | 9.6 | added | Newest released line. Joined at 9.6.0 once its two divergences were absorbed and both lines ran green live: the significant-events query routes left the public Streams API (five methods gated), and the visualizations search stopped accepting a JSON-encoded `fields` value (re-encoded as repeated keys, which both lines accept). |
| 2026-12-09 | 9.5 | **kept** | Reviewed when 9.6 joined. Kept: it is the older of exactly two lines, and Elastic still ships patches for it (9.5.7). No drop criterion fires: keeping it costs five more gated Streams methods, resolved through the same `CAPABILITIES` lookup, and no forked code path. |
| 2026-12-09 | 9.4 | **dropped** | The policy is two lines, and 9.6 made 9.4 the third. Extending the set to three was considered and rejected: the release gate would run three stacks, and 9.4 is the only line that still needs the `queries` upsert field and routes the two endpoints 9.5 removed. Nothing was removed from the client: the three 9.4-only capabilities stay, and work against a 9.4 server, because the client does not refuse a server outside the supported set. 9.4 is no longer tested. |

Dropped lines keep their row here. Deleting the record would erase the reasoning that a
future maintainer needs when the same question comes round.

## What a divergence looks like, and what to do with it

Five kinds seen so far, absorbed by three mechanisms. The full rationale is in the design
doc; this is the working summary.

| Kind | Example | Mechanism | Needs to know the version? |
| :--- | :--- | :--- | :--- |
| Response renamed or rewrapped | `GET /api/dashboards` moved from `{dashboards, page, total}` to `{data, meta{…}}` | an additive normalizer in `_compat.py` — add the missing spelling, remove nothing | no |
| Response key renamed | significant events: `significant_events` → `queries` | same | no |
| A field one line requires and the other rejects | `queries` in a stream upsert body — 9.4 requires it, 9.5 rejects it | a `CAPABILITIES` row for the **field**, checked before the body is built | yes |
| Endpoint removed | significant-events `_generate` and `_preview` (9.5); the query routes and the read (9.6) | a `CAPABILITIES` row plus `_require_capability()` in the method | yes |
| A query-string encoding one line accepts and another rejects | visualizations `fields`: 9.5 accepts a JSON-array string, 9.6 rejects it | the one spelling every line accepts — here repeated keys, with a lone value sent twice | no |
| Endpoint added | Alerting v2, data views v2, Discover sessions, links, markdowns, Cases attachments and field definitions, Fleet agent restart, Fleet data stream data, uninstall token rotation, Synthetics bulk monitor create, entity store history snapshots (9.6; the README table lists each method) | an open-ended `CAPABILITIES` row starting at the line that added it (keyed by method, by a whole namespace, or by a dotted group name such as `cases.attachments` shared by several methods), plus `_require_capability()` in each method | yes |

The rule that survives measurement: **responses can be absorbed without knowing the
version; a request can only when some spelling satisfies every line.** A response's shape
discriminates itself; a request has to be chosen before the server can object. Look for
the common spelling first — the `fields` case had one — and gate only when there is none.

Even so, the client has no version-branched *code path* — one field and seven methods each
resolve through the same `CAPABILITIES` table lookup, and everything else is identical on
both lines.

A row is a range of lines, `(first, last)`, both inclusive. `first` is the oldest line
measured to route the capability; `last` is the newest line that routes it, or `None`
while every line from `first` on still does. A removed endpoint has a closed row
(`streams.get_queries`: `("9.4", "9.5")`); an added endpoint has an open one (Alerting v2:
`("9.6", None)`). Two steps of the procedure touch the rows:

1. **A newer line joins the set.** Open rows cover it with no edit, so the new line is not
   refused anything 9.6 added; closed rows keep refusing it. The new line's live run is the
   check: if it removed an endpoint, the run shows a `404` and that row gets a `last`.
2. **The oldest line without the endpoint leaves the set.** The row now routes on every
   supported line, `test_every_gated_capability_names_real_lines` fails, and the row and
   its `_require_capability()` calls are removed.

`KibanaVersionError.available_on` and `capability_lines()` list the tested lines inside the
row, never a line nothing was run against. The tested lines are recorded in `TESTED_LINES`
in `kibana/_compat.py`: a line is added when it joins the supported set and stays after it
leaves.
For the same reason an open row proves nothing about a line newer than the set:
`capability_proven()` answers no there, and only `capability_available()` lets the call
through.

A `CAPABILITIES` row may name a line that has left the supported set. The three 9.4-only
rows do: they are still what was measured, they still make the refusal on 9.5 and 9.6 say
where the capability last existed, and removing the methods would break callers on 9.4
for no gain.

The maintainer deprecated those three capabilities on 2026-12-20 (0.11.0). Each use emits a
`DeprecationWarning` through `warn_9_4_only()` in `_compat.py`, whose
`DEPRECATED_9_4_ONLY` table must name exactly the rows that no supported line routes;
`test_deprecated_capabilities_are_exactly_the_ones_no_supported_line_routes` fails when a
new line leaves a capability with no supported line, so the deprecation question is asked
again then. Removing a deprecated capability removes its method or argument, its
`CAPABILITIES` row and its table entry in the same change, in a minor release.

## Untested is not unsupported, and both are stated

The client is tested against the pins and nothing else. Two honest consequences:

- **Other patches of a supported line** — `is_supported()` returns `True` for them,
  because the client's compatibility work is per-line. They are not tested, and the
  README says so.
- **Anything outside the supported set** — the client does not refuse to talk to it.
  `_require_capability()` fails open on an unrecognised version precisely because the
  client has measured nothing about that server and should not pretend otherwise.
  Calls behave exactly as they did before this framework existed: the server answers.
- **The one exception is a default the client adds.** `streams.upsert()` adds the
  `queries: []` default only where a `CAPABILITIES` row proves the server's line wants it
  (`_capability_proven()`, today 9.4). A line newer than the set, or a server whose
  version cannot be read, gets the newest measured body instead. Refusing on a guess
  blocks a call that might work; adding a field on a guess breaks one that would have:
  `queries: []` was the first thing to fail on 9.6.0.
