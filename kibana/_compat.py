"""Kibana server-version compatibility.

This module is the **single source of truth for the supported Kibana set**, and it
carries the pure functions that make one client contract hold across that set.

Two kinds of thing live here, and they are deliberately in the same file:

- **The declared set** (:data:`SUPPORTED_VERSIONS`, :data:`SUPPORT_DECISIONS`,
  :data:`TESTED_LINES`, :data:`CAPABILITIES`). Every other statement of the supported versions in this
  repository -- the CI matrixes, the release gate, the stack template, the README
  table, the cloud-environment page -- is a *mirror*, checked against this file by
  ``scripts/checks/supported-versions.py`` (``make versions``). Editing a mirror
  alone fails that gate.
- **The adapters** (:func:`normalize_dashboards_search`,
  :func:`normalize_significant_events`, :func:`capability_available`,
  :func:`capability_proven`). They are pure and
  do no I/O, so both the sync and async trees call the same code and the whole
  compatibility layer is unit-testable without a server.

Why the declared set ships inside the package rather than sitting in a data file:
:func:`is_supported` is a runtime question a caller can ask about the server they
just connected to, so the answer has to travel with the installed wheel. The gate
reads this file with :mod:`ast` instead of importing it, so generating a CI matrix
never requires the package to be installed first.

**The normalizers only ever add.** They never remove, rename, or overwrite a key the
server actually sent -- where a key they would add is already present, the server's
value wins. A caller who wants exactly what the server returned still has it.
"""

from __future__ import annotations

import re
from typing import Any

from kibana._utils import warn_deprecated

# ---------------------------------------------------------------------------
# The declared supported set
# ---------------------------------------------------------------------------

#: Supported Kibana minor lines, newest first, each with the exact patch this
#: repository provisions and tests against ("the pin").
#:
#: The policy is the two most recent minor lines at the latest patch of each. It is
#: stated in README "Version support" and in
#: ``docs/source/development/version-support.md``; the procedure for moving it
#: forward -- including the decision that must be recorded about the oldest line --
#: is on that page.
SUPPORTED_VERSIONS: tuple[tuple[str, str], ...] = (
    ("9.6", "9.6.0"),
    ("9.5", "9.5.9"),
)

#: Why each supported line is in the set, dated. A line may not enter
#: :data:`SUPPORTED_VERSIONS` without a row here, and dropping a line means moving
#: its row into the page's history table rather than deleting the record.
#:
#: Rows are ``(line, verdict, date, reason)``. ``verdict`` is ``"added"`` when the
#: line joined and ``"kept"`` when it survived a review it could have failed --
#: reviewing the oldest line is mandatory whenever a new one is added, so a "kept"
#: row is the evidence that the review actually happened.
SUPPORT_DECISIONS: tuple[tuple[str, str, str, str], ...] = (
    (
        "9.6",
        "added",
        "2026-12-09",
        "Newest released Kibana line. Joined at 9.6.0 once the client's two "
        "divergences from it were absorbed and both lines ran green live: the "
        "significant-events query routes left the public Streams API (gated), and "
        "the visualizations search stopped accepting a JSON-encoded `fields` value "
        "(re-encoded as repeated keys, which both lines accept).",
    ),
    (
        "9.5",
        "kept",
        "2026-12-09",
        "Reviewed when 9.6 joined and kept. It is the older of exactly two lines, "
        "so dropping it would leave the client single-version, and Elastic still "
        "ships patches for it (9.5.7). Keeping it costs five more gated Streams "
        "methods and no forked code path: every other call is identical on both "
        "lines.",
    ),
)

#: Every Kibana minor line this client has been tested on, oldest first. Append-only:
#: a line joins with its :data:`SUPPORTED_VERSIONS` entry and stays when it leaves that
#: set, because what was measured there stays measured. :func:`capability_lines` answers
#: in these lines, so without the record a dropped line that is no row's bound would
#: vanish from :attr:`kibana.exceptions.KibanaVersionError.available_on`.
TESTED_LINES: tuple[str, ...] = ("9.4", "9.5", "9.6")

#: Endpoints that exist on some Kibana lines and not others.
#:
#: Keyed by ``"<namespace>.<method>"``, or by a bare ``"<namespace>"`` that gates
#: every method of a namespace Kibana added whole (``alerting_v2``). The value is the
#: range of lines where the endpoint is routed, ``(first, last)``, both inclusive,
#: measured live rather than read from release notes (see
#: ``docs/evidence/multi-version-9.4.5-9.5.2.md``,
#: ``docs/evidence/multi-version-9.5.7-9.6.0.md`` and, for the rows of the endpoints
#: 9.6 added, ``docs/evidence/pre-release-review-0.10.0.md``):
#:
#: - ``first`` is the oldest line measured to route it -- the line that added it, or,
#:   for an endpoint older than anything measured, the oldest line measured (9.4).
#: - ``last`` is the newest line that routes it, or ``None`` while every line from
#:   ``first`` on still does. An endpoint Kibana added is open-ended, so a newer line
#:   joining :data:`SUPPORTED_VERSIONS` needs no edit here; its live run is what
#:   checks the row still holds, and a removal there sets ``last``.
#:
#: A bound may name a line that has since left :data:`SUPPORTED_VERSIONS`: the row is
#: still what was measured, and it is what tells a caller on a supported line where
#: the capability last existed.
#:
#: Kibana 9.5 moved significant-events *generation* and *preview* off the public
#: API. The replacement lives under ``/internal/significant_events/*``, which is
#: unversioned and outside this client's public-API remit, so the two methods are
#: gated rather than re-pointed.
#:
#: Kibana 9.6 finished that move: the significant-events *query* routes
#: (``/api/streams/{name}/queries``, ``.../queries/_bulk``, ``.../queries/{id}``) and
#: the read (``/api/streams/{name}/significant_events``) answer ``404`` on 9.6.0, and
#: their successors are ``/internal/streams/*`` and ``/internal/significant_events/*``
#: routes. The five methods are gated for the same reason as the first two.
#:
#: A request *field* is named the same way as a method when one line requires it and
#: another rejects it -- ``streams.upsert.queries`` is such a case, and the reason the
#: three-mechanism taxonomy in the design doc puts it under version gating rather than
#: request shaping: measured live, 9.4.5 **requires** ``queries`` in a stream upsert body
#: and 9.5.2 **rejects** it as an excess key (as does 9.6.0), so no single body satisfies
#: every line.
CAPABILITIES: dict[str, tuple[str, str | None]] = {
    "streams.generate_significant_events": ("9.4", "9.4"),
    "streams.preview_significant_events": ("9.4", "9.4"),
    "streams.upsert.queries": ("9.4", "9.4"),
    "streams.get_queries": ("9.4", "9.5"),
    "streams.bulk_queries": ("9.4", "9.5"),
    "streams.upsert_query": ("9.4", "9.5"),
    "streams.delete_query": ("9.4", "9.5"),
    "streams.get_significant_events": ("9.4", "9.5"),
    # Added, not removed: Kibana 9.6 introduced these APIs, so the row starts at 9.6
    # and stays open. A key with no dot names a whole namespace; every method of that
    # namespace is gated on it.
    "alerting_v2": ("9.6", None),
    "data_views_v2": ("9.6", None),
    "discover_sessions": ("9.6", None),
    "links": ("9.6", None),
    "markdowns": ("9.6", None),
    # A dotted key that is not a method name names a group of methods sharing one gate.
    "cases.attachments": ("9.6", None),
    "cases.field_definitions": ("9.6", None),
    "fleet.get_data_streams_data": ("9.6", None),
    "fleet_agents.restarts": ("9.6", None),
    "fleet_enrollment.rotate_uninstall_token": ("9.6", None),
    "synthetics.bulk_create_monitors": ("9.6", None),
    "entity_analytics.history_snapshot": ("9.6", None),
}

_VERSION_RE = re.compile(r"^\s*(\d+)\.(\d+)\.(\d+)")


class ServerVersionCache:
    """One resolved-once holder for the connected server's version string.

    Mirrors :class:`kibana._space_cache.SpaceValidationCache` in lifetime: a
    client and every clone ``options()`` makes of it talk to the same server, so
    they share one holder. ``resolved`` is separate from ``value`` so that a
    server which legitimately reports no version is cached as "looked up, and
    the answer was nothing" rather than being re-queried on every call.

    No TTL, unlike the space cache: a Kibana process does not change version
    under a live connection. A rolling upgrade behind a load balancer can serve
    two versions, and this cache will hold whichever answered first -- which is
    also the only honest thing a single string can say about that situation.
    """

    __slots__ = ("resolved", "value")

    def __init__(self) -> None:
        self.resolved: bool = False
        self.value: str | None = None


# ---------------------------------------------------------------------------
# Version arithmetic
# ---------------------------------------------------------------------------


def parse_version(value: str | None) -> tuple[int, int, int] | None:
    """Parse a Kibana version string into a comparable tuple.

    Tolerant on purpose: Kibana reports versions like ``"9.5.2"`` but a
    snapshot or build-qualified string (``"9.5.2-SNAPSHOT"``) must still compare
    as ``(9, 5, 2)`` rather than blowing up a caller's request.

    Args:
        value: A version string, or ``None``.

    Returns:
        ``(major, minor, patch)``, or ``None`` when *value* is missing or does not
        begin with a dotted numeric triple.

    Example:
        >>> parse_version("9.5.2")
        (9, 5, 2)
        >>> parse_version("9.5.2-SNAPSHOT")
        (9, 5, 2)
        >>> parse_version("not a version") is None
        True
    """
    if not value or not isinstance(value, str):
        return None
    match = _VERSION_RE.match(value)
    if match is None:
        return None
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)))


def minor_line(value: str | None) -> str | None:
    """Return the minor line of a version string, e.g. ``"9.5.2"`` -> ``"9.5"``.

    Args:
        value: A version string, or ``None``.

    Returns:
        The ``"<major>.<minor>"`` line, or ``None`` when *value* is unparseable.
    """
    parsed = parse_version(value)
    if parsed is None:
        return None
    return f"{parsed[0]}.{parsed[1]}"


def supported_lines() -> tuple[str, ...]:
    """The supported minor lines, newest first."""
    return tuple(line for line, _pin in SUPPORTED_VERSIONS)


def supported_pins() -> tuple[str, ...]:
    """The tested patch of each supported line, newest first."""
    return tuple(pin for _line, pin in SUPPORTED_VERSIONS)


def is_supported(value: str | None) -> bool:
    """Whether a server version falls on a supported line.

    Membership is by *line*, not by pin: other patches of a supported line are
    expected to work and are simply not the patch this repository tests. A version
    that cannot be parsed is not supported -- the honest answer to "is this in the
    set" when the version is unreadable is "no", not "assume so".

    Args:
        value: A version string as reported by ``GET /api/status``.

    Example:
        >>> is_supported("9.5.0")   # a supported line, an untested patch
        True
        >>> is_supported("9.3.9")
        False
    """
    return minor_line(value) in supported_lines()


# ---------------------------------------------------------------------------
# Capability gating
# ---------------------------------------------------------------------------


def _line_key(line: str) -> tuple[int, int]:
    """``"9.6"`` -> ``(9, 6)``, for ordering minor lines."""
    major, minor = line.split(".")
    return (int(major), int(minor))


def _in_range(line: str, bounds: tuple[str, str | None]) -> bool:
    """Whether *line* falls within a ``CAPABILITIES`` row, both bounds inclusive."""
    first, last = bounds
    key = _line_key(line)
    if key < _line_key(first):
        return False
    return last is None or key <= _line_key(last)


def capability_lines(capability: str) -> tuple[str, ...]:
    """The tested Kibana lines on which *capability* is routed, oldest first.

    Only :data:`TESTED_LINES` are named: a range covers lines nobody tested, and
    naming those would claim a measurement that never happened.

    An unknown capability is treated as present everywhere: this table exists to
    record measured absences, and a name missing from it means nothing was measured
    to be absent.

    Example:
        >>> capability_lines("streams.get_queries")
        ('9.4', '9.5')
    """
    bounds = CAPABILITIES.get(capability)
    if bounds is None:
        return tuple(reversed(supported_lines()))
    return tuple(line for line in TESTED_LINES if _in_range(line, bounds))


def capability_available(capability: str, server_version: str | None) -> bool:
    """Whether *capability* exists on the server at *server_version*.

    Returns ``True`` when the version is unknown or off the supported set. Both are
    deliberate: the client must not refuse a call it cannot prove will fail, and the
    server is the authority on its own routes. The caller then gets whatever the
    server says, which is the pre-existing behavior.
    """
    line = minor_line(server_version)
    if line is None or line not in supported_lines():
        return True
    bounds = CAPABILITIES.get(capability)
    return bounds is None or _in_range(line, bounds)


def capability_proven(capability: str, server_version: str | None) -> bool:
    """Whether *capability* was measured present on the line of *server_version*.

    The strict counterpart of :func:`capability_available`, for the one case where
    failing open is the wrong default: *adding* something the caller did not ask
    for. :func:`capability_available` decides whether to refuse a call, and refusing
    on a guess is worse than letting the server answer. Defaulting an optional
    request field is the opposite case: a field the server does not accept breaks a
    call that would otherwise have worked, so it is added only where a ``CAPABILITIES``
    row proves the line wants it.

    The line need not be in the supported set: a row records what was measured, and
    a line that has left the set (9.4) still gets what it was measured to need. An
    unreadable version, or a line newer than anything measured, proves nothing --
    even inside an open-ended row, which says what is *expected* there, not what was
    measured.

    Example:
        >>> capability_proven("streams.upsert.queries", "9.4.10")
        True
        >>> capability_proven("streams.upsert.queries", "9.7.0")
        False
        >>> capability_proven("streams.upsert.queries", None)
        False
    """
    line = minor_line(server_version)
    return line is not None and line in capability_lines(capability)


# ---------------------------------------------------------------------------
# Deprecations
# ---------------------------------------------------------------------------

#: Capabilities routed only on Kibana 9.4, which left the supported set on
#: 2026-12-09, mapped to the name a caller sees in the warning. The maintainer
#: deprecated them on 2026-12-20; they still work against a 9.4 server and will be
#: removed in a later release, together with their ``CAPABILITIES`` rows.
DEPRECATED_9_4_ONLY: dict[str, str] = {
    "streams.generate_significant_events": "streams.generate_significant_events()",
    "streams.preview_significant_events": "streams.preview_significant_events()",
    "streams.upsert.queries": "streams.upsert(queries=...)",
}


def warn_9_4_only(capability: str) -> None:
    """Warn that the caller used a deprecated capability only Kibana 9.4 routes.

    Called first thing in the deprecated method, before any version check or
    request, so the caller is warned whatever the server is. ``stacklevel=4``
    points the warning at the caller's line: frame 1 is :func:`warn_deprecated`,
    frame 2 this function, frame 3 the client method, frame 4 the caller. For the
    async client that holds when the caller awaits the method directly; a
    coroutine run through ``asyncio.gather()`` or ``create_task()`` has the
    event loop as its caller, so the warning names an ``asyncio`` frame.
    """
    warn_deprecated(
        f"{DEPRECATED_9_4_ONLY[capability]} is deprecated and will be removed in "
        "a future release of kibana-py. It works only on Kibana 9.4, which is no "
        "longer a supported line; Kibana 9.5 and later have no public API for it.",
        stacklevel=4,
    )


# ---------------------------------------------------------------------------
# Response normalization
# ---------------------------------------------------------------------------


def normalize_dashboards_search(body: Any) -> Any:
    """Give a dashboards search response both spellings of its envelope.

    Kibana 9.4 answers ``GET /api/dashboards`` with ``{"dashboards": [...],
    "page": N, "total": N}``. Kibana 9.5 answers the same request with
    ``{"data": [...], "meta": {"total": N, "page": N, "per_page": N}}`` -- the list
    was renamed and the counters moved into a nested object.

    This adds whichever spelling is missing, so a caller reading ``body["total"]``
    and a caller reading ``body["meta"]["total"]`` both work on both lines. Nothing
    the server sent is removed or overwritten.

    The list is *aliased*, not copied: ``body["data"] is body["dashboards"]``. They
    are the same collection, and copying a search page to keep two spellings in sync
    would be both wasteful and a lie about their relationship.

    Args:
        body: The parsed response body. Anything that is not a ``dict`` is returned
            untouched -- normalization never turns an unexpected payload into an
            exception on a call that would otherwise have succeeded.

    Returns:
        The same object, mutated in place.
    """
    if not isinstance(body, dict):
        return body

    # 9.5 -> 9.4 spelling.
    if "data" in body and "dashboards" not in body:
        body["dashboards"] = body["data"]
    meta = body.get("meta")
    if isinstance(meta, dict):
        for key in ("total", "page", "per_page"):
            if key in meta and key not in body:
                body[key] = meta[key]

    # 9.4 -> 9.5 spelling.
    if "dashboards" in body and "data" not in body:
        body["data"] = body["dashboards"]
    if "meta" not in body:
        derived = {
            key: body[key] for key in ("total", "page", "per_page") if key in body
        }
        if derived:
            body["meta"] = derived

    return body


def normalize_significant_events(body: Any) -> Any:
    """Give a significant-events response both spellings of its query list.

    Kibana 9.4 returns ``{"significant_events": [...], "aggregated_occurrences":
    [...]}``. Kibana 9.5 renamed the first key to ``"queries"`` and left the second
    alone. This adds whichever name is missing, aliasing the same list.

    Args:
        body: The parsed response body; non-``dict`` payloads pass through.

    Returns:
        The same object, mutated in place.
    """
    if not isinstance(body, dict):
        return body

    if "queries" in body and "significant_events" not in body:
        body["significant_events"] = body["queries"]
    elif "significant_events" in body and "queries" not in body:
        body["queries"] = body["significant_events"]

    return body
