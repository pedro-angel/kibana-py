"""Async Kibana Visualizations API client."""

from __future__ import annotations

from typing import Any

from elastic_transport import ObjectApiResponse

from kibana._async.client.utils import AsyncNamespaceClient, _quote


def _string_array(value: str | list[str]) -> list[str]:
    """Encode a string-array query parameter the way every supported Kibana accepts.

    The Visualizations API validates ``fields`` and ``search_fields`` as arrays,
    and the supported lines disagree about every spelling but one. Measured live:

    - a single bare value (``fields=title``) is a ``400`` on 9.5 and on 9.6;
    - a JSON array string (``fields=["title"]``) is accepted by 9.5 and is a
      ``400`` on 9.6 (``expected array, received string``);
    - repeated keys (``fields=title&fields=description``) are accepted by both.

    So the value is sent as repeated keys. A single entry is sent twice
    (``fields=title&fields=title``), because one occurrence of a key reaches the
    server as a string, not as a one-element array; the server treats the
    duplicate as the same field.

    An empty list yields no values, and the parameter is then left out of the
    request: there is no spelling of an empty array that both lines accept.

    :param value: A single field name or a list of field names
    :return: The values to send as repeated keys (never exactly one)
    """
    values = [value] if isinstance(value, str) else list(value)
    if len(values) == 1:
        values = values * 2
    return values


class AsyncVisualizationsClient(AsyncNamespaceClient):
    """Async client for the Kibana Visualizations HTTP API.

    Technical preview in 9.4 (added in 9.4.0). Manages Lens visualizations
    (metric, XY, pie, gauge, heatmap, tag cloud, region map, datatable,
    mosaic, treemap, waffle, legacy metric) through the ``/api/visualizations``
    endpoints. Responses use the same ``{id, data, meta}`` envelope as the
    Dashboards API: ``data`` holds the chart configuration and ``meta`` holds
    timestamps and version information.

    All operations support Kibana spaces via the ``space_id`` parameter or a
    space-scoped client created with ``client.space("my-space")``.

    Example:
        >>> from kibana import AsyncKibana
        >>> client = AsyncKibana("http://localhost:5601", api_key="...")
        >>>
        >>> # Create a metric visualization
        >>> created = await client.visualizations.create(
        ...     data={
        ...         "type": "metric",
        ...         "title": "Total log documents",
        ...         "data_source": {
        ...             "type": "data_view_spec",
        ...             "index_pattern": "logs-*",
        ...         },
        ...         "query": {"expression": "", "language": "kql"},
        ...         "metrics": [{"type": "primary", "operation": "count"}],
        ...     }
        ... )
        >>> viz_id = created.body["id"]
        >>>
        >>> # Search visualizations by title
        >>> results = await client.visualizations.get_all(query="Total log*")
        >>> print(results.body["meta"]["total"])
    """

    async def get_all(
        self,
        *,
        query: str | None = None,
        search_fields: str | list[str] | None = None,
        fields: str | list[str] | None = None,
        page: int | None = None,
        per_page: int | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Search visualizations.

        Technical preview in 9.4. Returns a paginated envelope with a ``data``
        array of ``{id, data, meta}`` items and a ``meta`` object containing
        ``page``, ``per_page`` and ``total``.

        Args:
            query: Text to match against ``search_fields``. Supports simple
                query syntax (e.g. trailing ``*`` wildcards).
            search_fields: Attribute field(s) the ``query`` is matched
                against (e.g. ``["title"]``). Note: on live Kibana 9.5.7 and
                9.6.0 this parameter triggers a ``500 Internal Server Error``
                (server-side bug in the technical preview API, present since
                9.4); prefer ``query`` alone until fixed upstream.
            fields: Attribute field(s) to return in the ``data`` payload of
                each result (e.g. ``["title"]``); omit to return the full
                visualization configuration. Note: on live Kibana 9.6.0 this
                parameter passes validation but triggers a ``500 Internal
                Server Error`` whenever the search matches existing objects
                (server-side bug in the technical preview API, first seen on
                9.4.3; not re-measured with matching objects on 9.5.7).
            page: Page number (default 1).
            per_page: Results per page (default 20, maximum 1000).
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation for this call.

        Returns:
            ObjectApiResponse with ``data`` (list of visualizations) and
            ``meta`` (``page``, ``per_page``, ``total``).

        Raises:
            BadRequestError: If a query parameter is invalid.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.

        Example:
            >>> results = await client.visualizations.get_all(
            ...     query="sales*", per_page=10
            ... )
            >>> for item in results.body["data"]:
            ...     print(item["id"], item["data"]["title"])
        """
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/visualizations", space_id)
        params: dict[str, Any] = {}
        if query is not None:
            params["query"] = query
        if search_fields is not None:
            params["search_fields"] = _string_array(search_fields)
        if fields is not None:
            params["fields"] = _string_array(fields)
        if page is not None:
            params["page"] = page
        if per_page is not None:
            params["per_page"] = per_page
        return await self.perform_request(
            "GET",
            path,
            params=params or None,
            headers={"accept": "application/json"},
        )

    async def create(
        self,
        *,
        data: dict[str, Any],
        overwrite: bool | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create a visualization.

        Technical preview in 9.4. The server assigns the visualization ID and
        returns the created object in the ``{id, data, meta}`` envelope.

        Args:
            data: Visualization configuration (the Lens API config). Must
                include ``type`` (one of ``metric``, ``xy``, ``pie``,
                ``gauge``, ``heatmap``, ``tagcloud``, ``regionmap``,
                ``datatable``, ``mosaic``, ``treemap``, ``waffle`` or a legacy
                metric), a ``data_source`` (data view reference or spec),
                a ``query`` filter and the chart-type-specific dimensions
                (e.g. ``metrics`` for metric charts).
            overwrite: When True, overwrite an existing object on ID clash.
            space_id: Optional space ID to create the visualization in.
            validate_spaces: Override space validation for this call.

        Returns:
            ObjectApiResponse with ``id``, ``data`` (normalized configuration)
            and ``meta`` (``created_at``, ``updated_at``, ``version`` ...).

        Raises:
            BadRequestError: If the configuration fails schema validation.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.

        Example:
            >>> created = await client.visualizations.create(
            ...     data={
            ...         "type": "metric",
            ...         "title": "Order count",
            ...         "data_source": {
            ...             "type": "data_view_spec",
            ...             "index_pattern": "orders-*",
            ...         },
            ...         "query": {"expression": "", "language": "kql"},
            ...         "metrics": [{"type": "primary", "operation": "count"}],
            ...     }
            ... )
            >>> print(created.body["id"])
        """
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/visualizations", space_id)
        params: dict[str, Any] = {}
        if overwrite is not None:
            params["overwrite"] = overwrite
        return await self.perform_request(
            "POST",
            path,
            params=params or None,
            body=data,
            headers={"accept": "application/json"},
        )

    async def get(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Get a visualization by ID.

        Technical preview in 9.4.

        Args:
            id: The visualization ID.
            space_id: Optional space ID to read the visualization from.
            validate_spaces: Override space validation for this call.

        Returns:
            ObjectApiResponse with ``id``, ``data`` (the visualization
            configuration) and ``meta``.

        Raises:
            NotFoundError: If no visualization exists with the given ID.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.

        Example:
            >>> viz = await client.visualizations.get(id="my-viz-id")
            >>> print(viz.body["data"]["title"])
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/visualizations/{_quote(id)}", space_id)
        return await self.perform_request(
            "GET",
            path,
            headers={"accept": "application/json"},
        )

    async def update(
        self,
        *,
        id: str,
        data: dict[str, Any],
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Update (or create with a chosen ID) a visualization.

        Technical preview in 9.4. The body fully replaces the stored
        configuration. If no visualization exists with the given ID the
        server creates one (upsert; HTTP 201 instead of 200).

        Args:
            id: The visualization ID to update or create.
            data: Full visualization configuration (same shape as ``create``).
            space_id: Optional space ID the visualization lives in.
            validate_spaces: Override space validation for this call.

        Returns:
            ObjectApiResponse with the updated ``id``, ``data`` and ``meta``.

        Raises:
            BadRequestError: If the configuration fails schema validation.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.

        Example:
            >>> updated = await client.visualizations.update(
            ...     id="my-viz-id",
            ...     data={
            ...         "type": "metric",
            ...         "title": "Order count (renamed)",
            ...         "data_source": {
            ...             "type": "data_view_spec",
            ...             "index_pattern": "orders-*",
            ...         },
            ...         "query": {"expression": "", "language": "kql"},
            ...         "metrics": [{"type": "primary", "operation": "count"}],
            ...     },
            ... )
            >>> print(updated.body["data"]["title"])
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/visualizations/{_quote(id)}", space_id)
        return await self.perform_request(
            "PUT",
            path,
            body=data,
            headers={"accept": "application/json"},
        )

    async def delete(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Delete a visualization by ID.

        Technical preview in 9.4. Returns HTTP 204 with an empty body on
        success.

        Args:
            id: The visualization ID to delete.
            space_id: Optional space ID the visualization lives in.
            validate_spaces: Override space validation for this call.

        Returns:
            ObjectApiResponse with an empty body (HTTP 204 No Content).

        Raises:
            NotFoundError: If no visualization exists with the given ID.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.

        Example:
            >>> await client.visualizations.delete(id="my-viz-id")
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/visualizations/{_quote(id)}", space_id)
        return await self.perform_request(
            "DELETE",
            path,
            headers={"accept": "application/json"},
        )
