"""Kibana Discover sessions API client."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from elastic_transport import ObjectApiResponse

from kibana._async.client.utils import AsyncNamespaceClient, _quote

if TYPE_CHECKING:
    from kibana._async.client import AsyncKibana

_DISCOVER_SESSIONS_HINT = (
    "The Discover sessions API was added in Kibana 9.6; on earlier lines Discover "
    "sessions are saved objects of type 'search' (client.saved_objects)."
)


class AsyncDiscoverSessionsClient(AsyncNamespaceClient):
    """Client for the Kibana Discover sessions API.

    A Discover session (formerly a saved search) stores one or more Discover
    tabs: a data source, a query, columns and sorting. Kibana 9.6 added this API so
    they can be managed without the saved objects API.

    Example:
        >>> session = await client.discover_sessions.create(
        ...     title="Web logs",
        ...     tabs=[{
        ...         "id": "logs",
        ...         "label": "Logs",
        ...         "data_source": {"type": "data_view_spec", "index_pattern": "logs-*",
        ...                         "time_field": "@timestamp"},
        ...         "query": {"language": "kql", "expression": "response: 200"},
        ...     }],
        ... )
    """

    def __init__(
        self,
        client: AsyncKibana,
        default_space_id: str | None = None,
        validate_spaces: bool = True,
    ) -> None:
        """Initialize the AsyncDiscoverSessionsClient.

        Args:
            client: The parent AsyncKibana client instance to delegate requests to.
            default_space_id: Optional default space ID for all operations.
            validate_spaces: Whether to validate space existence before
                space-scoped operations (default: True).
        """
        super().__init__(client, default_space_id, validate_spaces)

    async def get_all(
        self,
        *,
        page: int | None = None,
        per_page: int | None = None,
        query: str | None = None,
        tags: list[str] | None = None,
        excluded_tags: list[str] | None = None,
        tag_names: list[str] | None = None,
        excluded_tag_names: list[str] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """List Discover sessions.

        ``GET /api/discover_sessions``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            page: Page number, starting at 1.
            per_page: Results per page (at most 1000).
            query: Full-text search over the title and description
                (``simple_query_string``).
            tags: Only items with any of these tag ids.
            excluded_tags: Leave out items with any of these tag ids.
            tag_names: Only items with any of these tag names.
            excluded_tag_names: Leave out items with any of these tag names.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``data`` (one entry per item: ``id``, a
            summary under ``data``, and ``meta``) and ``meta`` (``page``,
            ``per_page``, ``total``).

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        await self._require_capability(
            "discover_sessions",
            _DISCOVER_SESSIONS_HINT,
        )
        params: dict[str, Any] = {}
        if page is not None:
            params["page"] = page
        if per_page is not None:
            params["per_page"] = per_page
        if query is not None:
            params["query"] = query
        if tags is not None:
            params["tags"] = tags
        if excluded_tags is not None:
            params["excluded_tags"] = excluded_tags
        if tag_names is not None:
            params["tag_names"] = tag_names
        if excluded_tag_names is not None:
            params["excluded_tag_names"] = excluded_tag_names
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/discover_sessions", space_id)
        return await self.perform_request(
            "GET",
            path,
            params=params or None,
        )

    async def create(
        self,
        *,
        title: str,
        tabs: list[dict[str, Any]],
        description: str | None = None,
        tags: list[str] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create a Discover session with a server-generated id.

        ``POST /api/discover_sessions``

        To create or replace a Discover session with an id you choose, use
        update.

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            title: Title of the Discover session.
            tabs: Ordered tabs. Each needs a stable unique ``id``, a ``label``
                and a ``data_source``; ``query``, ``column_order`` and sorting are
                optional.
            description: Short description.
            tags: Tag ids to attach.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` (the Discover session's
            fields) and ``meta`` (version, timestamps, ``managed``).

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not title:
            raise ValueError("Parameter 'title' is required")
        if not tabs:
            raise ValueError("Parameter 'tabs' is required")
        await self._require_capability(
            "discover_sessions",
            _DISCOVER_SESSIONS_HINT,
        )
        body: dict[str, Any] = {"title": title, "tabs": tabs}
        if description is not None:
            body["description"] = description
        if tags is not None:
            body["tags"] = tags
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/discover_sessions", space_id)
        return await self.perform_request(
            "POST",
            path,
            body=body,
        )

    async def get(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Get one Discover session.

        ``GET /api/discover_sessions/{id}``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The Discover session identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` (the Discover session's
            fields) and ``meta``.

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
            "discover_sessions",
            _DISCOVER_SESSIONS_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/discover_sessions/{_quote(id)}", space_id)
        return await self.perform_request(
            "GET",
            path,
        )

    async def update(
        self,
        *,
        id: str,
        title: str,
        tabs: list[dict[str, Any]],
        description: str | None = None,
        tags: list[str] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create or replace the Discover session with the given id.

        ``PUT /api/discover_sessions/{id}``

        The request replaces the whole Discover session; fields you leave out
        are reset.

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The Discover session identifier.
            title: Title of the Discover session.
            tabs: Ordered tabs. Each needs a stable unique ``id``, a ``label``
                and a ``data_source``; ``query``, ``column_order`` and sorting are
                optional.
            description: Short description.
            tags: Tag ids to attach.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` and ``meta`` of the stored
            Discover session.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        if not title:
            raise ValueError("Parameter 'title' is required")
        if not tabs:
            raise ValueError("Parameter 'tabs' is required")
        await self._require_capability(
            "discover_sessions",
            _DISCOVER_SESSIONS_HINT,
        )
        body: dict[str, Any] = {"title": title, "tabs": tabs}
        if description is not None:
            body["description"] = description
        if tags is not None:
            body["tags"] = tags
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/discover_sessions/{_quote(id)}", space_id)
        return await self.perform_request(
            "PUT",
            path,
            body=body,
        )

    async def delete(
        self,
        *,
        id: str,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Delete a Discover session.

        ``DELETE /api/discover_sessions/{id}``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The Discover session identifier.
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
            "discover_sessions",
            _DISCOVER_SESSIONS_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/discover_sessions/{_quote(id)}", space_id)
        return await self.perform_request(
            "DELETE",
            path,
        )
