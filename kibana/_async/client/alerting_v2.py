"""Kibana Alerting v2 API client."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from elastic_transport import ObjectApiResponse

from kibana._async.client.utils import AsyncNamespaceClient, _quote
from kibana._utils import warn_deprecated

if TYPE_CHECKING:
    from kibana._async.client import AsyncKibana

_ALERTING_V2_HINT = (
    "Alerting v2 was added in Kibana 9.6; on earlier lines use client.alerting "
    "(rules) and client.connectors (actions)."
)


# Fields the PATCH schemas mark nullable (Kibana 9.6.0 OpenAPI spec): sending
# JSON null clears them. The others cannot be cleared.
_RULE_CLEARABLE = ("artifacts", "grouping", "no_data", "recovery", "state_transition")
_ACTION_POLICY_CLEARABLE = ("description", "grouping", "matcher", "throttle")


def _apply_clear(
    body: dict[str, Any], clear: list[str] | None, clearable: tuple[str, ...]
) -> None:
    """Add each field named in *clear* to *body* as JSON ``null``.

    Raises ValueError, before the update is sent, for a field that cannot be
    cleared or that is also given a value in the same call, and TypeError for
    a bare string (which would otherwise be read one character at a time).
    """
    if isinstance(clear, str):
        raise TypeError("'clear' takes a list of field names, not a string")
    # dict.fromkeys drops repeats, so a field listed twice is cleared once.
    for field in dict.fromkeys(clear or ()):
        if field not in clearable:
            raise ValueError(
                f"Cannot clear {field!r}; clearable fields: {', '.join(clearable)}"
            )
        if field in body:
            raise ValueError(f"{field!r} is both set and cleared")
        body[field] = None


def _warn_empty_update(method: str, body: dict[str, Any]) -> None:
    """Warn that an update names no field, which a later release will refuse.

    Kibana 9.6.0 answers 200 to an empty PATCH body and writes the object anyway:
    ``updated_at`` moves, and so does a rule's ``version``, with nothing changed.
    Only a call that passes no field at all is meant. An empty value such as
    ``metadata={}`` is sent as given, because what ``{}`` means differs by field
    (Kibana accepts it for some and answers 400 for others).

    ``stacklevel=4`` names the caller's line: frame 1 is :func:`warn_deprecated`,
    frame 2 this function, frame 3 the client method, frame 4 the caller. For the
    async client that holds when the caller awaits the method directly; a coroutine
    run through ``asyncio.gather()`` or ``create_task()`` has the event loop as its
    caller, so the warning names an ``asyncio`` frame.
    """
    if not body:
        warn_deprecated(
            f"alerting_v2.{method}() without a field to change or clear is "
            "deprecated and will raise ValueError in a future release of kibana-py. "
            "Kibana accepts the empty update and rewrites the object with nothing "
            "changed.",
            stacklevel=4,
        )


class AsyncAlertingV2Client(AsyncNamespaceClient):
    """Client for the Kibana Alerting v2 API.

    Alerting v2 is Kibana's ES|QL-based alerting system, added in Kibana 9.6
    next to the classic alerting framework (:attr:`Kibana.alerting`). It has
    three resources:

    - **Rules** run an ES|QL query on a schedule and raise alerts when it
      breaches.
    - **Action policies** match alerts (by tag, rule, and so on) and send
      them to destinations, with grouping, throttling and snoozing. Creating,
      updating, replacing or enabling one needs an Enterprise license;
      reading, disabling, snoozing, deleting and rotating its API key work
      on any license.
    - **Alerts** can be acknowledged, activated or deactivated, assigned and
      tagged, one at a time or in bulk.

    Every endpoint is space-aware: pass ``space_id`` to target a space.

    Example:
        >>> rule = await client.alerting_v2.create_rule(
        ...     kind="alert",
        ...     metadata={"name": "Host CPU high"},
        ...     query={
        ...         "base": "FROM metrics-* | STATS avg_cpu = AVG(host.cpu.usage) BY host.name",
        ...         "breach": {"segment": "WHERE avg_cpu > 0.9"},
        ...     },
        ...     schedule={"every": "1m", "lookback": "5m"},
        ...     no_data={"strategy": "keep_last"},
        ...     recovery={"strategy": "no_breach"},
        ... )
        >>> await client.alerting_v2.disable_rule(id=rule.body["id"])
    """

    def __init__(
        self,
        client: AsyncKibana,
        default_space_id: str | None = None,
        validate_spaces: bool = True,
    ) -> None:
        """Initialize the AsyncAlertingV2Client.

        Args:
            client: The parent AsyncKibana client instance to delegate requests to.
            default_space_id: Optional default space ID for all operations.
            validate_spaces: Whether to validate space existence before
                space-scoped operations (default: True).
        """
        super().__init__(client, default_space_id, validate_spaces)

    async def list_rules(
        self,
        *,
        page: int | None = None,
        per_page: int | None = None,
        filter: str | None = None,
        search: str | None = None,
        sort_field: str | None = None,
        sort_order: str | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """List Alerting v2 rules.

        ``GET /api/alerting/v2/rules``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            page: Page number, starting at 1.
            per_page: Items per page.
            filter: KQL filter on the resource's fields.
            search: Free-text search.
            sort_field: Field to sort by (rules: ``kind``, ``enabled`` or
                ``name``).
            sort_order: ``"asc"`` or ``"desc"``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``items``, ``total``, ``page`` and
            ``per_page``.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.

        Example:
            >>> rules = await client.alerting_v2.list_rules(per_page=50)
            >>> print(rules.body["total"])
        """
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        params: dict[str, Any] = {}
        if page is not None:
            params["page"] = page
        if per_page is not None:
            params["per_page"] = per_page
        if filter is not None:
            params["filter"] = filter
        if search is not None:
            params["search"] = search
        if sort_field is not None:
            params["sort_field"] = sort_field
        if sort_order is not None:
            params["sort_order"] = sort_order
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/alerting/v2/rules", space_id)
        return await self.perform_request(
            "GET",
            path,
            params=params or None,
        )

    async def get_rule(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Get one Alerting v2 rule.

        ``GET /api/alerting/v2/rules/{id}``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The rule identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the rule.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/alerting/v2/rules/{_quote(id)}", space_id)
        return await self.perform_request(
            "GET",
            path,
        )

    async def create_rule(
        self,
        *,
        kind: str,
        metadata: dict[str, Any],
        query: dict[str, Any],
        schedule: dict[str, Any],
        artifacts: list[Any] | None = None,
        grouping: dict[str, Any] | None = None,
        no_data: dict[str, Any] | None = None,
        recovery: dict[str, Any] | None = None,
        state_transition: dict[str, Any] | None = None,
        time_field: str | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create an Alerting v2 rule with a server-generated id.

        ``POST /api/alerting/v2/rules``

        To create or replace a rule with an id you choose, use put_rule.

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            kind: Rule kind: ``"alert"`` raises alerts; ``"signal"`` records
                breaches without alert lifecycle.
            metadata: Rule metadata: ``name`` (required), ``description``,
                ``tags``, ``routing_tags``, ``builder``.
            query: ES|QL query: ``base`` and an optional ``breach`` segment.
                A recovery query goes in ``recovery``.
            schedule: How often the rule runs: ``every`` and ``lookback`` (for
                example ``{"every": "1m", "lookback": "5m"}``).
            artifacts: Related artifacts (for example dashboards or runbooks)
                linked to the rule.
            grouping: Alert grouping, for example ``{"fields":
                ["host.name"]}``.
            no_data: Behavior when the query returns no data, for example
                ``{"strategy": "keep_last"}``. Kibana requires it, with
                ``recovery``, when ``kind`` is ``"alert"``.
            recovery: Recovery strategy, for example ``{"strategy":
                "no_breach"}``. Kibana requires it, with ``no_data``, when
                ``kind`` is ``"alert"``.
            state_transition: Counts needed to move between pending, active
                and recovering.
            time_field: Time field the lookback window applies to (default
                ``@timestamp``).
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the created rule, including its ``id``.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.

        Example:
            >>> rule = await client.alerting_v2.create_rule(
            ...     kind="alert",
            ...     metadata={"name": "Host CPU high"},
            ...     query={"base": "FROM metrics-* | STATS c = COUNT(*)", "breach": {"segment": "WHERE c > 100"}},
            ...     schedule={"every": "1m", "lookback": "5m"},
            ...     no_data={"strategy": "keep_last"},
            ...     recovery={"strategy": "no_breach"},
            ... )
        """
        if not kind:
            raise ValueError("Parameter 'kind' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {
            "kind": kind,
            "metadata": metadata,
            "query": query,
            "schedule": schedule,
        }
        if artifacts is not None:
            body["artifacts"] = artifacts
        if grouping is not None:
            body["grouping"] = grouping
        if no_data is not None:
            body["no_data"] = no_data
        if recovery is not None:
            body["recovery"] = recovery
        if state_transition is not None:
            body["state_transition"] = state_transition
        if time_field is not None:
            body["time_field"] = time_field
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/alerting/v2/rules", space_id)
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def put_rule(
        self,
        *,
        id: str,
        kind: str,
        metadata: dict[str, Any],
        query: dict[str, Any],
        schedule: dict[str, Any],
        artifacts: list[Any] | None = None,
        grouping: dict[str, Any] | None = None,
        no_data: dict[str, Any] | None = None,
        recovery: dict[str, Any] | None = None,
        state_transition: dict[str, Any] | None = None,
        time_field: str | None = None,
        enabled: bool | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create or replace an Alerting v2 rule with the given id.

        ``PUT /api/alerting/v2/rules/{id}``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The rule identifier.
            kind: Rule kind: ``"alert"`` raises alerts; ``"signal"`` records
                breaches without alert lifecycle.
            metadata: Rule metadata: ``name`` (required), ``description``,
                ``tags``, ``routing_tags``, ``builder``.
            query: ES|QL query: ``base`` and an optional ``breach`` segment.
                A recovery query goes in ``recovery``.
            schedule: How often the rule runs: ``every`` and ``lookback`` (for
                example ``{"every": "1m", "lookback": "5m"}``).
            artifacts: Related artifacts (for example dashboards or runbooks)
                linked to the rule.
            grouping: Alert grouping, for example ``{"fields":
                ["host.name"]}``.
            no_data: Behavior when the query returns no data, for example
                ``{"strategy": "keep_last"}``. Kibana requires it, with
                ``recovery``, when ``kind`` is ``"alert"``.
            recovery: Recovery strategy, for example ``{"strategy":
                "no_breach"}``. Kibana requires it, with ``no_data``, when
                ``kind`` is ``"alert"``.
            state_transition: Counts needed to move between pending, active
                and recovering.
            time_field: Time field the lookback window applies to (default
                ``@timestamp``).
            enabled: Whether the rule is enabled.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the stored rule.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            ValueError: If a required parameter is empty.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        if not kind:
            raise ValueError("Parameter 'kind' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {
            "kind": kind,
            "metadata": metadata,
            "query": query,
            "schedule": schedule,
        }
        if artifacts is not None:
            body["artifacts"] = artifacts
        if grouping is not None:
            body["grouping"] = grouping
        if no_data is not None:
            body["no_data"] = no_data
        if recovery is not None:
            body["recovery"] = recovery
        if state_transition is not None:
            body["state_transition"] = state_transition
        if time_field is not None:
            body["time_field"] = time_field
        if enabled is not None:
            body["enabled"] = enabled
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/alerting/v2/rules/{_quote(id)}", space_id)
        return await self.perform_request(
            "PUT",
            path,
            body=body,
        )

    async def update_rule(
        self,
        *,
        id: str,
        metadata: dict[str, Any] | None = None,
        query: dict[str, Any] | None = None,
        schedule: dict[str, Any] | None = None,
        artifacts: list[Any] | None = None,
        grouping: dict[str, Any] | None = None,
        no_data: dict[str, Any] | None = None,
        recovery: dict[str, Any] | None = None,
        state_transition: dict[str, Any] | None = None,
        time_field: str | None = None,
        clear: list[str] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Update some fields of an Alerting v2 rule.

        ``PATCH /api/alerting/v2/rules/{id}``

        Only the fields you pass change; a field left as ``None`` is not sent.
        Passing no field at all is deprecated: it still sends the update, which
        rewrites the object with nothing changed, and a later release will
        refuse it.
        To clear ``artifacts``, ``grouping``, ``no_data``, ``recovery`` or
        ``state_transition``, name it in ``clear``: it is sent as JSON
        ``null``. An ``alert`` rule must keep ``recovery`` and ``no_data``
        (Kibana 9.6.0 answers 400 to clearing them), so those two can be
        cleared only on a ``signal`` rule. A rule's kind cannot be changed.

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The rule identifier.
            metadata: Rule metadata to change: ``name``, ``description``,
                ``tags``, ``routing_tags``, ``builder``. A ``None`` inside it is
                sent as JSON ``null``, which the PATCH schema accepts for all
                of them except ``name``.
            query: ES|QL query: ``base`` and an optional ``breach`` segment.
                A recovery query goes in ``recovery``.
            schedule: How often the rule runs: ``every`` and ``lookback`` (for
                example ``{"every": "1m", "lookback": "5m"}``).
            artifacts: Related artifacts (for example dashboards or runbooks)
                linked to the rule.
            grouping: Alert grouping, for example ``{"fields":
                ["host.name"]}``.
            no_data: Behavior when the query returns no data, for example
                ``{"strategy": "keep_last"}``.
            recovery: Recovery strategy, for example ``{"strategy":
                "no_breach"}``.
            state_transition: Counts needed to move between pending, active
                and recovering.
            time_field: Time field the lookback window applies to (default
                ``@timestamp``).
            clear: Fields to clear, sent as JSON ``null``: any of
                ``"artifacts"``, ``"grouping"``, ``"no_data"``,
                ``"recovery"``, ``"state_transition"``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the updated rule.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty, or ``clear`` names a
                field that cannot be cleared or that is also given a value.
            TypeError: If ``clear`` is a string rather than a list.
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {}
        if metadata is not None:
            body["metadata"] = metadata
        if query is not None:
            body["query"] = query
        if schedule is not None:
            body["schedule"] = schedule
        if artifacts is not None:
            body["artifacts"] = artifacts
        if grouping is not None:
            body["grouping"] = grouping
        if no_data is not None:
            body["no_data"] = no_data
        if recovery is not None:
            body["recovery"] = recovery
        if state_transition is not None:
            body["state_transition"] = state_transition
        if time_field is not None:
            body["time_field"] = time_field
        _apply_clear(body, clear, _RULE_CLEARABLE)
        _warn_empty_update("update_rule", body)
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/alerting/v2/rules/{_quote(id)}", space_id)
        return await self.perform_request(
            "PATCH",
            path,
            body=body,
        )

    async def delete_rule(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Delete an Alerting v2 rule.

        ``DELETE /api/alerting/v2/rules/{id}``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The rule identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with an empty body (HTTP 204).

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/alerting/v2/rules/{_quote(id)}", space_id)
        return await self.perform_request(
            "DELETE",
            path,
        )

    async def enable_rule(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Enable an Alerting v2 rule.

        ``POST /api/alerting/v2/rules/{id}/_enable``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The rule identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the parsed response body.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/rules/{_quote(id)}/_enable", space_id
        )
        return await self.perform_request(
            "POST",
            path,
        )

    async def disable_rule(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Disable an Alerting v2 rule.

        ``POST /api/alerting/v2/rules/{id}/_disable``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The rule identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the parsed response body.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/rules/{_quote(id)}/_disable", space_id
        )
        return await self.perform_request(
            "POST",
            path,
        )

    async def run_rule(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Run an Alerting v2 rule now, outside its schedule.

        ``POST /api/alerting/v2/rules/{id}/_run``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The rule identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with an empty body (HTTP 202): the run is
            queued.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            ConflictError: If the rule is already running (``RULE_ALREADY_RUNNING``),
                which happens right after it is created or enabled.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/rules/{_quote(id)}/_run", space_id
        )
        return await self.perform_request(
            "POST",
            path,
        )

    async def bulk_create_rules(
        self,
        *,
        items: list[dict[str, Any]],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create several Alerting v2 rules (up to 100) in one request.

        ``POST /api/alerting/v2/rules/_bulk_create``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            items: Rule definitions, each shaped like create_rule's arguments,
                with an optional ``id`` and ``enabled``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with created rules in ``items`` and failures in
            ``errors``; the call succeeds even when some fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not items:
            raise ValueError("Parameter 'items' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"items": items}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/alerting/v2/rules/_bulk_create", space_id)
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_get_rules(
        self,
        *,
        ids: list[str],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Get several Alerting v2 rules in one request.

        ``POST /api/alerting/v2/rules/_bulk_get``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            ids: Identifiers to act on.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the found rules in ``items`` and, in
            ``errors``, one entry per id that matched no rule (code
            ``RULE_NOT_FOUND``). The call succeeds even when some ids match
            nothing.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not ids:
            raise ValueError("Parameter 'ids' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"ids": ids}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/alerting/v2/rules/_bulk_get", space_id)
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_delete_rules(
        self,
        *,
        ids: list[str],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Delete several Alerting v2 rules in one request.

        ``POST /api/alerting/v2/rules/_bulk_delete``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            ids: Identifiers to act on.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not ids:
            raise ValueError("Parameter 'ids' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"ids": ids}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/alerting/v2/rules/_bulk_delete", space_id)
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_enable_rules(
        self,
        *,
        ids: list[str],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Enable several Alerting v2 rules in one request.

        ``POST /api/alerting/v2/rules/_bulk_enable``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            ids: Identifiers to act on.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not ids:
            raise ValueError("Parameter 'ids' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"ids": ids}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/alerting/v2/rules/_bulk_enable", space_id)
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_disable_rules(
        self,
        *,
        ids: list[str],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Disable several Alerting v2 rules in one request.

        ``POST /api/alerting/v2/rules/_bulk_disable``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            ids: Identifiers to act on.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not ids:
            raise ValueError("Parameter 'ids' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"ids": ids}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/alerting/v2/rules/_bulk_disable", space_id)
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_update_rules_api_key(
        self,
        *,
        ids: list[str],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Regenerate the API key of several Alerting v2 rules in one request.

        ``POST /api/alerting/v2/rules/_bulk_update_api_key``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            ids: Identifiers to act on.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not ids:
            raise ValueError("Parameter 'ids' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"ids": ids}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/rules/_bulk_update_api_key", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def delete_rules_by_query(
        self,
        *,
        filter: str | None = None,
        search: str | None = None,
        match_all: bool | None = None,
        force: bool | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Delete the Alerting v2 rules a query selects.

        ``POST /api/alerting/v2/rules/_delete_by_query``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            filter: KQL filter selecting the rules.
            search: Free-text search selecting the rules.
            match_all: ``True`` selects every rule. One of ``filter``,
                ``search`` or ``match_all`` is required.
            force: ``True`` executes the operation. Left out or ``False``,
                Kibana only previews it: the response holds ``match_count`` and a
                ``sample`` of matching ids, and nothing changes.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse. Without ``force=True``: a preview with
            ``match_count`` and ``sample``. With it: the result of the
            operation.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {}
        if filter is not None:
            body["filter"] = filter
        if search is not None:
            body["search"] = search
        if match_all is not None:
            body["match_all"] = match_all
        if force is not None:
            body["force"] = force
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/rules/_delete_by_query", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def enable_rules_by_query(
        self,
        *,
        filter: str | None = None,
        search: str | None = None,
        match_all: bool | None = None,
        force: bool | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Enable the Alerting v2 rules a query selects.

        ``POST /api/alerting/v2/rules/_enable_by_query``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            filter: KQL filter selecting the rules.
            search: Free-text search selecting the rules.
            match_all: ``True`` selects every rule. One of ``filter``,
                ``search`` or ``match_all`` is required.
            force: ``True`` executes the operation. Left out or ``False``,
                Kibana only previews it: the response holds ``match_count`` and a
                ``sample`` of matching ids, and nothing changes.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse. Without ``force=True``: a preview with
            ``match_count`` and ``sample``. With it: the result of the
            operation.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {}
        if filter is not None:
            body["filter"] = filter
        if search is not None:
            body["search"] = search
        if match_all is not None:
            body["match_all"] = match_all
        if force is not None:
            body["force"] = force
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/rules/_enable_by_query", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def disable_rules_by_query(
        self,
        *,
        filter: str | None = None,
        search: str | None = None,
        match_all: bool | None = None,
        force: bool | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Disable the Alerting v2 rules a query selects.

        ``POST /api/alerting/v2/rules/_disable_by_query``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            filter: KQL filter selecting the rules.
            search: Free-text search selecting the rules.
            match_all: ``True`` selects every rule. One of ``filter``,
                ``search`` or ``match_all`` is required.
            force: ``True`` executes the operation. Left out or ``False``,
                Kibana only previews it: the response holds ``match_count`` and a
                ``sample`` of matching ids, and nothing changes.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse. Without ``force=True``: a preview with
            ``match_count`` and ``sample``. With it: the result of the
            operation.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {}
        if filter is not None:
            body["filter"] = filter
        if search is not None:
            body["search"] = search
        if match_all is not None:
            body["match_all"] = match_all
        if force is not None:
            body["force"] = force
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/rules/_disable_by_query", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def update_rules_api_key_by_query(
        self,
        *,
        filter: str | None = None,
        search: str | None = None,
        match_all: bool | None = None,
        force: bool | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Regenerate the API key of the Alerting v2 rules a query selects.

        ``POST /api/alerting/v2/rules/_update_api_key_by_query``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            filter: KQL filter selecting the rules.
            search: Free-text search selecting the rules.
            match_all: ``True`` selects every rule. One of ``filter``,
                ``search`` or ``match_all`` is required.
            force: ``True`` executes the operation. Left out or ``False``,
                Kibana only previews it: the response holds ``match_count`` and a
                ``sample`` of matching ids, and nothing changes.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse. Without ``force=True``: a preview with
            ``match_count`` and ``sample``. With it: the result of the
            operation.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {}
        if filter is not None:
            body["filter"] = filter
        if search is not None:
            body["search"] = search
        if match_all is not None:
            body["match_all"] = match_all
        if force is not None:
            body["force"] = force
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/rules/_update_api_key_by_query", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def get_rule_execution_history(
        self,
        *,
        page: int | None = None,
        per_page: int | None = None,
        sort_field: str | None = None,
        sort_order: str | None = None,
        from_: str | None = None,
        to: str | None = None,
        search: str | None = None,
        rule_ids: list[str] | None = None,
        outcomes: list[str] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """List Alerting v2 rule executions.

        ``GET /api/alerting/v2/execution_history/rules``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            page: Page number, starting at 1 (default 1).
            per_page: Items per page (default 20).
            sort_field: Field to sort by; Kibana lists the allowed values
                (``started_at`` or ``duration_ms`` for rules, ``dispatched_at``
                for action policies).
            sort_order: ``"asc"`` or ``"desc"`` (default ``"desc"``).
            from_: Start of the time range (ISO 8601 or date math).
            to: End of the time range.
            search: Free-text search.
            rule_ids: Only executions of these rules.
            outcomes: Only executions with these outcomes.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``items``, ``total``, ``page`` and
            ``per_page``.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        params: dict[str, Any] = {}
        if page is not None:
            params["page"] = page
        if per_page is not None:
            params["per_page"] = per_page
        if sort_field is not None:
            params["sort_field"] = sort_field
        if sort_order is not None:
            params["sort_order"] = sort_order
        if from_ is not None:
            params["from"] = from_
        if to is not None:
            params["to"] = to
        if search is not None:
            params["search"] = search
        if rule_ids is not None:
            params["rule_ids"] = rule_ids
        if outcomes is not None:
            params["outcomes"] = outcomes
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/execution_history/rules", space_id
        )
        return await self.perform_request(
            "GET",
            path,
            params=params or None,
        )

    async def list_action_policies(
        self,
        *,
        page: int | None = None,
        per_page: int | None = None,
        filter: str | None = None,
        search: str | None = None,
        sort_field: str | None = None,
        sort_order: str | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """List Alerting v2 action policies.

        ``GET /api/alerting/v2/action_policies``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            page: Page number, starting at 1.
            per_page: Items per page.
            filter: KQL filter on the resource's fields.
            search: Free-text search.
            sort_field: Field to sort by: ``name``, ``created_at`` or
                ``updated_at``.
            sort_order: ``"asc"`` or ``"desc"``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``items``, ``total``, ``page`` and
            ``per_page``.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        params: dict[str, Any] = {}
        if page is not None:
            params["page"] = page
        if per_page is not None:
            params["per_page"] = per_page
        if filter is not None:
            params["filter"] = filter
        if search is not None:
            params["search"] = search
        if sort_field is not None:
            params["sort_field"] = sort_field
        if sort_order is not None:
            params["sort_order"] = sort_order
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/alerting/v2/action_policies", space_id)
        return await self.perform_request(
            "GET",
            path,
            params=params or None,
        )

    async def get_action_policy(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Get one Alerting v2 action policy.

        ``GET /api/alerting/v2/action_policies/{id}``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The action policy identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the parsed response body.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/action_policies/{_quote(id)}", space_id
        )
        return await self.perform_request(
            "GET",
            path,
        )

    async def create_action_policy(
        self,
        *,
        name: str,
        destinations: list[dict[str, Any]],
        description: str | None = None,
        grouping: dict[str, Any] | None = None,
        matcher: dict[str, Any] | None = None,
        throttle: dict[str, Any] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create an Alerting v2 action policy with a server-generated id.

        ``POST /api/alerting/v2/action_policies``

        To create or replace a policy with an id you choose, use
        put_action_policy.

        Kibana 9.6 and later; generally available, but it needs an Enterprise
        license: below that Kibana answers 403 (AuthorizationException). On a
        supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            name: Action policy name.
            destinations: Where matched alerts go; each entry has ``type`` and
                ``id`` (for example ``{"type": "workflow", "id": "..."}``).
            description: Action policy description.
            grouping: Notification grouping, for example ``{"mode":
                "per_alert"}``.
            matcher: Which alerts the policy applies to, for example
                ``{"tags": ["production"]}``.
            throttle: Throttling, for example ``{"strategy":
                "on_status_change"}``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the created policy, including its ``id``.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not name:
            raise ValueError("Parameter 'name' is required")
        if not destinations:
            raise ValueError("Parameter 'destinations' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"name": name, "destinations": destinations}
        if description is not None:
            body["description"] = description
        if grouping is not None:
            body["grouping"] = grouping
        if matcher is not None:
            body["matcher"] = matcher
        if throttle is not None:
            body["throttle"] = throttle
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/alerting/v2/action_policies", space_id)
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def put_action_policy(
        self,
        *,
        id: str,
        name: str,
        destinations: list[dict[str, Any]],
        description: str | None = None,
        grouping: dict[str, Any] | None = None,
        matcher: dict[str, Any] | None = None,
        throttle: dict[str, Any] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create or replace an Alerting v2 action policy with the given id.

        ``PUT /api/alerting/v2/action_policies/{id}``

        Kibana 9.6 and later; generally available, but it needs an Enterprise
        license: below that Kibana answers 403 (AuthorizationException). On a
        supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The action policy identifier.
            name: Action policy name.
            destinations: Where matched alerts go; each entry has ``type`` and
                ``id`` (for example ``{"type": "workflow", "id": "..."}``).
            description: Action policy description.
            grouping: Notification grouping, for example ``{"mode":
                "per_alert"}``.
            matcher: Which alerts the policy applies to, for example
                ``{"tags": ["production"]}``.
            throttle: Throttling, for example ``{"strategy":
                "on_status_change"}``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the parsed response body.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            ValueError: If a required parameter is empty.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        if not name:
            raise ValueError("Parameter 'name' is required")
        if not destinations:
            raise ValueError("Parameter 'destinations' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"name": name, "destinations": destinations}
        if description is not None:
            body["description"] = description
        if grouping is not None:
            body["grouping"] = grouping
        if matcher is not None:
            body["matcher"] = matcher
        if throttle is not None:
            body["throttle"] = throttle
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/action_policies/{_quote(id)}", space_id
        )
        return await self.perform_request(
            "PUT",
            path,
            body=body,
        )

    async def update_action_policy(
        self,
        *,
        id: str,
        name: str | None = None,
        destinations: list[dict[str, Any]] | None = None,
        description: str | None = None,
        grouping: dict[str, Any] | None = None,
        matcher: dict[str, Any] | None = None,
        throttle: dict[str, Any] | None = None,
        clear: list[str] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Update some fields of an Alerting v2 action policy.

        ``PATCH /api/alerting/v2/action_policies/{id}``

        Only the fields you pass change; a field left as ``None`` is not sent.
        Passing no field at all is deprecated: it still sends the update, which
        rewrites the object with nothing changed, and a later release will
        refuse it.
        To clear ``description``, ``grouping``, ``matcher`` or ``throttle``,
        name it in ``clear``: it is sent as JSON ``null``.

        Kibana 9.6 and later; generally available, but it needs an Enterprise
        license: below that Kibana answers 403 (AuthorizationException). On a
        supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The action policy identifier.
            name: Action policy name.
            destinations: Where matched alerts go; each entry has ``type`` and
                ``id`` (for example ``{"type": "workflow", "id": "..."}``).
            description: Action policy description.
            grouping: Notification grouping, for example ``{"mode":
                "per_alert"}``.
            matcher: Which alerts the policy applies to, for example
                ``{"tags": ["production"]}``.
            throttle: Throttling, for example ``{"strategy":
                "on_status_change"}``.
            clear: Fields to clear, sent as JSON ``null``: any of
                ``"description"``, ``"grouping"``, ``"matcher"``,
                ``"throttle"``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the parsed response body.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty, or ``clear`` names a
                field that cannot be cleared or that is also given a value.
            TypeError: If ``clear`` is a string rather than a list.
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {}
        if name is not None:
            body["name"] = name
        if destinations is not None:
            body["destinations"] = destinations
        if description is not None:
            body["description"] = description
        if grouping is not None:
            body["grouping"] = grouping
        if matcher is not None:
            body["matcher"] = matcher
        if throttle is not None:
            body["throttle"] = throttle
        _apply_clear(body, clear, _ACTION_POLICY_CLEARABLE)
        _warn_empty_update("update_action_policy", body)
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/action_policies/{_quote(id)}", space_id
        )
        return await self.perform_request(
            "PATCH",
            path,
            body=body,
        )

    async def delete_action_policy(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Delete an Alerting v2 action policy.

        ``DELETE /api/alerting/v2/action_policies/{id}``

        Kibana 9.6 and later; generally available and usable on any license,
        so existing policies can still be maintained after an Enterprise
        license lapses. On a supported line without it (9.5) the call is
        refused with KibanaVersionError before anything is sent.

        Args:
            id: The action policy identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with an empty body (HTTP 204).

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/action_policies/{_quote(id)}", space_id
        )
        return await self.perform_request(
            "DELETE",
            path,
        )

    async def enable_action_policy(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Enable an Alerting v2 action policy.

        ``POST /api/alerting/v2/action_policies/{id}/_enable``

        Kibana 9.6 and later; generally available, but it needs an Enterprise
        license: below that Kibana answers 403 (AuthorizationException). On a
        supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The action policy identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the parsed response body.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/action_policies/{_quote(id)}/_enable", space_id
        )
        return await self.perform_request(
            "POST",
            path,
        )

    async def disable_action_policy(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Disable an Alerting v2 action policy.

        ``POST /api/alerting/v2/action_policies/{id}/_disable``

        Kibana 9.6 and later; generally available and usable on any license,
        so existing policies can still be maintained after an Enterprise
        license lapses. On a supported line without it (9.5) the call is
        refused with KibanaVersionError before anything is sent.

        Args:
            id: The action policy identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the parsed response body.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/action_policies/{_quote(id)}/_disable", space_id
        )
        return await self.perform_request(
            "POST",
            path,
        )

    async def snooze_action_policy(
        self,
        *,
        id: str,
        snoozed_until: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Snooze an Alerting v2 action policy until a time.

        ``POST /api/alerting/v2/action_policies/{id}/_snooze``

        Kibana 9.6 and later; generally available and usable on any license,
        so existing policies can still be maintained after an Enterprise
        license lapses. On a supported line without it (9.5) the call is
        refused with KibanaVersionError before anything is sent.

        Args:
            id: The action policy identifier.
            snoozed_until: ISO 8601 time the snooze ends.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the parsed response body.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            ValueError: If a required parameter is empty.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        if not snoozed_until:
            raise ValueError("Parameter 'snoozed_until' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"snoozed_until": snoozed_until}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/action_policies/{_quote(id)}/_snooze", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def unsnooze_action_policy(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """End the snooze of an Alerting v2 action policy.

        ``POST /api/alerting/v2/action_policies/{id}/_unsnooze``

        Kibana 9.6 and later; generally available and usable on any license,
        so existing policies can still be maintained after an Enterprise
        license lapses. On a supported line without it (9.5) the call is
        refused with KibanaVersionError before anything is sent.

        Args:
            id: The action policy identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the parsed response body.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/action_policies/{_quote(id)}/_unsnooze", space_id
        )
        return await self.perform_request(
            "POST",
            path,
        )

    async def update_action_policy_api_key(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Regenerate the API key of an Alerting v2 action policy.

        ``POST /api/alerting/v2/action_policies/{id}/_update_api_key``

        Kibana 9.6 and later; generally available and usable on any license,
        so existing policies can still be maintained after an Enterprise
        license lapses. On a supported line without it (9.5) the call is
        refused with KibanaVersionError before anything is sent.

        Args:
            id: The action policy identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with the parsed response body.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/action_policies/{_quote(id)}/_update_api_key", space_id
        )
        return await self.perform_request(
            "POST",
            path,
        )

    async def bulk_delete_action_policies(
        self,
        *,
        ids: list[str],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Delete several Alerting v2 action policies in one request.

        ``POST /api/alerting/v2/action_policies/_bulk_delete``

        Kibana 9.6 and later; generally available and usable on any license,
        so existing policies can still be maintained after an Enterprise
        license lapses. On a supported line without it (9.5) the call is
        refused with KibanaVersionError before anything is sent.

        Args:
            ids: Identifiers to act on.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not ids:
            raise ValueError("Parameter 'ids' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"ids": ids}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/action_policies/_bulk_delete", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_enable_action_policies(
        self,
        *,
        ids: list[str],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Enable several Alerting v2 action policies in one request.

        ``POST /api/alerting/v2/action_policies/_bulk_enable``

        Kibana 9.6 and later; generally available, but it needs an Enterprise
        license: below that Kibana answers 403 (AuthorizationException). On a
        supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            ids: Identifiers to act on.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not ids:
            raise ValueError("Parameter 'ids' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"ids": ids}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/action_policies/_bulk_enable", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_disable_action_policies(
        self,
        *,
        ids: list[str],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Disable several Alerting v2 action policies in one request.

        ``POST /api/alerting/v2/action_policies/_bulk_disable``

        Kibana 9.6 and later; generally available and usable on any license,
        so existing policies can still be maintained after an Enterprise
        license lapses. On a supported line without it (9.5) the call is
        refused with KibanaVersionError before anything is sent.

        Args:
            ids: Identifiers to act on.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not ids:
            raise ValueError("Parameter 'ids' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"ids": ids}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/action_policies/_bulk_disable", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_snooze_action_policies(
        self,
        *,
        ids: list[str],
        snoozed_until: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Snooze several Alerting v2 action policies in one request.

        ``POST /api/alerting/v2/action_policies/_bulk_snooze``

        Kibana 9.6 and later; generally available and usable on any license,
        so existing policies can still be maintained after an Enterprise
        license lapses. On a supported line without it (9.5) the call is
        refused with KibanaVersionError before anything is sent.

        Args:
            ids: Identifiers to act on.
            snoozed_until: ISO 8601 time the snooze ends.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not ids:
            raise ValueError("Parameter 'ids' is required")
        if not snoozed_until:
            raise ValueError("Parameter 'snoozed_until' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"ids": ids, "snoozed_until": snoozed_until}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/action_policies/_bulk_snooze", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_unsnooze_action_policies(
        self,
        *,
        ids: list[str],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """End the snooze of several Alerting v2 action policies in one request.

        ``POST /api/alerting/v2/action_policies/_bulk_unsnooze``

        Kibana 9.6 and later; generally available and usable on any license,
        so existing policies can still be maintained after an Enterprise
        license lapses. On a supported line without it (9.5) the call is
        refused with KibanaVersionError before anything is sent.

        Args:
            ids: Identifiers to act on.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not ids:
            raise ValueError("Parameter 'ids' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"ids": ids}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/action_policies/_bulk_unsnooze", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_update_action_policies_api_key(
        self,
        *,
        ids: list[str],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Regenerate the API key of several Alerting v2 action policies in one request.

        ``POST /api/alerting/v2/action_policies/_bulk_update_api_key``

        Kibana 9.6 and later; generally available and usable on any license,
        so existing policies can still be maintained after an Enterprise
        license lapses. On a supported line without it (9.5) the call is
        refused with KibanaVersionError before anything is sent.

        Args:
            ids: Identifiers to act on.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not ids:
            raise ValueError("Parameter 'ids' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"ids": ids}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/action_policies/_bulk_update_api_key", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def get_action_policy_execution_history(
        self,
        *,
        page: int | None = None,
        per_page: int | None = None,
        sort_field: str | None = None,
        sort_order: str | None = None,
        from_: str | None = None,
        to: str | None = None,
        search: str | None = None,
        rule_ids: list[str] | None = None,
        outcomes: list[str] | None = None,
        alert_ids: list[str] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """List Alerting v2 action policy executions.

        ``GET /api/alerting/v2/execution_history/action_policies``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            page: Page number, starting at 1 (default 1).
            per_page: Items per page (default 20).
            sort_field: Field to sort by; Kibana lists the allowed values
                (``started_at`` or ``duration_ms`` for rules, ``dispatched_at``
                for action policies).
            sort_order: ``"asc"`` or ``"desc"`` (default ``"desc"``).
            from_: Start of the time range (ISO 8601 or date math).
            to: End of the time range.
            search: Free-text search.
            rule_ids: Only executions of these rules.
            outcomes: Only executions with these outcomes.
            alert_ids: Only executions for these alerts.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``items``, ``total``, ``page`` and
            ``per_page``.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        params: dict[str, Any] = {}
        if page is not None:
            params["page"] = page
        if per_page is not None:
            params["per_page"] = per_page
        if sort_field is not None:
            params["sort_field"] = sort_field
        if sort_order is not None:
            params["sort_order"] = sort_order
        if from_ is not None:
            params["from"] = from_
        if to is not None:
            params["to"] = to
        if search is not None:
            params["search"] = search
        if rule_ids is not None:
            params["rule_ids"] = rule_ids
        if outcomes is not None:
            params["outcomes"] = outcomes
        if alert_ids is not None:
            params["alert_ids"] = alert_ids
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/execution_history/action_policies", space_id
        )
        return await self.perform_request(
            "GET",
            path,
            params=params or None,
        )

    async def ack_alert(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Acknowledge an Alerting v2 alert.

        ``POST /api/alerting/v2/alerts/{id}/_ack``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The alert identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with an empty body (HTTP 204).

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/alerts/{_quote(id)}/_ack", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def unack_alert(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Remove the acknowledgement of an Alerting v2 alert.

        ``POST /api/alerting/v2/alerts/{id}/_unack``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The alert identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with an empty body (HTTP 204).

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/alerts/{_quote(id)}/_unack", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def activate_alert(
        self,
        *,
        id: str,
        reason: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Activate an Alerting v2 alert.

        ``POST /api/alerting/v2/alerts/{id}/_activate``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The alert identifier.
            reason: Why the alert is activated.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with an empty body (HTTP 204).

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            ValueError: If a required parameter is empty.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        if not reason:
            raise ValueError("Parameter 'reason' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"reason": reason}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/alerts/{_quote(id)}/_activate", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def deactivate_alert(
        self,
        *,
        id: str,
        reason: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Deactivate an Alerting v2 alert.

        ``POST /api/alerting/v2/alerts/{id}/_deactivate``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The alert identifier.
            reason: Why the alert is deactivated.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with an empty body (HTTP 204).

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            ValueError: If a required parameter is empty.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        if not reason:
            raise ValueError("Parameter 'reason' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"reason": reason}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/alerts/{_quote(id)}/_deactivate", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def assign_alert(
        self,
        *,
        id: str,
        assignee_uid: str | None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Assign an Alerting v2 alert to a user.

        ``POST /api/alerting/v2/alerts/{id}/_assign``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The alert identifier.
            assignee_uid: User profile id of the assignee, or ``None`` to
                unassign.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with an empty body (HTTP 204).

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            ValueError: If a required parameter is empty.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"assignee_uid": assignee_uid}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/alerts/{_quote(id)}/_assign", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def tag_alert(
        self,
        *,
        id: str,
        tags: list[str] | None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Set the tags of an Alerting v2 alert.

        ``POST /api/alerting/v2/alerts/{id}/_tag``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The alert identifier.
            tags: Tags to set on the alert (at least one); ``None`` clears
                them.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with an empty body (HTTP 204).

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            ValueError: If a required parameter is empty.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"tags": tags}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            f"/api/alerting/v2/alerts/{_quote(id)}/_tag", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_ack_alerts(
        self,
        *,
        items: list[dict[str, Any]],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Acknowledge several Alerting v2 alerts in one request.

        ``POST /api/alerting/v2/alerts/_bulk_ack``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            items: One entry per alert: ``{"alert_id": ...}``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not items:
            raise ValueError("Parameter 'items' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"items": items}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/alerting/v2/alerts/_bulk_ack", space_id)
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_unack_alerts(
        self,
        *,
        items: list[dict[str, Any]],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Remove the acknowledgement of several Alerting v2 alerts in one request.

        ``POST /api/alerting/v2/alerts/_bulk_unack``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            items: One entry per alert: ``{"alert_id": ...}``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not items:
            raise ValueError("Parameter 'items' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"items": items}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/alerting/v2/alerts/_bulk_unack", space_id)
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_activate_alerts(
        self,
        *,
        items: list[dict[str, Any]],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Activate several Alerting v2 alerts in one request.

        ``POST /api/alerting/v2/alerts/_bulk_activate``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            items: One entry per alert: ``{"alert_id": ..., "reason": ...}``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not items:
            raise ValueError("Parameter 'items' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"items": items}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/alerts/_bulk_activate", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_deactivate_alerts(
        self,
        *,
        items: list[dict[str, Any]],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Deactivate several Alerting v2 alerts in one request.

        ``POST /api/alerting/v2/alerts/_bulk_deactivate``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            items: One entry per alert: ``{"alert_id": ..., "reason": ...}``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not items:
            raise ValueError("Parameter 'items' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"items": items}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(
            "/api/alerting/v2/alerts/_bulk_deactivate", space_id
        )
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_assign_alerts(
        self,
        *,
        items: list[dict[str, Any]],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Assign several Alerting v2 alerts in one request.

        ``POST /api/alerting/v2/alerts/_bulk_assign``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            items: One entry per alert: ``{"alert_id": ..., "assignee_uid":
                ...}`` (``None`` unassigns).
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not items:
            raise ValueError("Parameter 'items' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"items": items}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/alerting/v2/alerts/_bulk_assign", space_id)
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def bulk_tag_alerts(
        self,
        *,
        items: list[dict[str, Any]],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Tag several Alerting v2 alerts in one request.

        ``POST /api/alerting/v2/alerts/_bulk_tag``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            items: One entry per alert: ``{"alert_id": ..., "tags": [...]}``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``affected_count`` and ``errors`` (one
            entry per id that failed, with a code and message). The call
            succeeds even when some ids fail.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not items:
            raise ValueError("Parameter 'items' is required")
        await self._require_capability(
            "alerting_v2",
            _ALERTING_V2_HINT,
        )
        body: dict[str, Any] = {"items": items}
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/alerting/v2/alerts/_bulk_tag", space_id)
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )
