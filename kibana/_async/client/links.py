"""Kibana links library API client."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from elastic_transport import ObjectApiResponse

from kibana._async.client.utils import AsyncNamespaceClient, _quote

if TYPE_CHECKING:
    from kibana._async.client import AsyncKibana

_LINKS_HINT = (
    "The links library API was added in Kibana 9.6; on earlier lines links panels "
    "are saved objects of type 'links' (client.saved_objects)."
)


class AsyncLinksClient(AsyncNamespaceClient):
    """Client for the Kibana links library API.

    A links library item is a reusable dashboard panel holding a list of links
    to dashboards or external URLs. The API is experimental in Kibana 9.6 and may
    change.

    Example:
        >>> item = await client.links.create(
        ...     title="Runbooks",
        ...     layout="vertical",
        ...     links=[{"type": "externalLink", "destination": "https://example.com",
        ...             "label": "On-call guide"}],
        ... )
    """

    def __init__(
        self,
        client: AsyncKibana,
        default_space_id: str | None = None,
        validate_spaces: bool = True,
    ) -> None:
        """Initialize the AsyncLinksClient.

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
        """List links library items.

        ``GET /api/links``

        Kibana 9.6 and later; experimental in Kibana and usable on a Basic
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
            "links",
            _LINKS_HINT,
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
        path = self._build_space_path("/api/links", space_id)
        return await self.perform_request(
            "GET",
            path,
            params=params or None,
        )

    async def create(
        self,
        *,
        title: str,
        links: list[dict[str, Any]],
        description: str | None = None,
        layout: str | None = None,
        tags: list[str] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create a links library item with a server-generated id.

        ``POST /api/links``

        To create or replace a links library item with an id you choose, use
        update.

        Kibana 9.6 and later; experimental in Kibana and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            title: Title of the links panel.
            links: Links, each with ``type`` (``"dashboardLink"`` or
                ``"externalLink"``), ``destination`` and an optional ``label``.
            description: Description.
            layout: ``"horizontal"`` or ``"vertical"``.
            tags: Tag ids to attach.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` (the links library item's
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
        if not links:
            raise ValueError("Parameter 'links' is required")
        await self._require_capability(
            "links",
            _LINKS_HINT,
        )
        body: dict[str, Any] = {"title": title, "links": links}
        if description is not None:
            body["description"] = description
        if layout is not None:
            body["layout"] = layout
        if tags is not None:
            body["tags"] = tags
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/links", space_id)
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
        """Get one links library item.

        ``GET /api/links/{id}``

        Kibana 9.6 and later; experimental in Kibana and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The links library item identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` (the links library item's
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
            "links",
            _LINKS_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/links/{_quote(id)}", space_id)
        return await self.perform_request(
            "GET",
            path,
        )

    async def update(
        self,
        *,
        id: str,
        title: str,
        links: list[dict[str, Any]],
        description: str | None = None,
        layout: str | None = None,
        tags: list[str] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create or replace the links library item with the given id.

        ``PUT /api/links/{id}``

        The request replaces the whole links library item; fields you leave
        out are reset.

        Kibana 9.6 and later; experimental in Kibana and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The links library item identifier.
            title: Title of the links panel.
            links: Links, each with ``type`` (``"dashboardLink"`` or
                ``"externalLink"``), ``destination`` and an optional ``label``.
            description: Description.
            layout: ``"horizontal"`` or ``"vertical"``.
            tags: Tag ids to attach.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` and ``meta`` of the stored
            links library item.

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
        if not links:
            raise ValueError("Parameter 'links' is required")
        await self._require_capability(
            "links",
            _LINKS_HINT,
        )
        body: dict[str, Any] = {"title": title, "links": links}
        if description is not None:
            body["description"] = description
        if layout is not None:
            body["layout"] = layout
        if tags is not None:
            body["tags"] = tags
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/links/{_quote(id)}", space_id)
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
        """Delete a links library item.

        ``DELETE /api/links/{id}``

        Kibana 9.6 and later; experimental in Kibana and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The links library item identifier.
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
            "links",
            _LINKS_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/links/{_quote(id)}", space_id)
        return await self.perform_request(
            "DELETE",
            path,
        )
