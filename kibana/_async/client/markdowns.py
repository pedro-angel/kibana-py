"""Kibana markdown library API client."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from elastic_transport import ObjectApiResponse

from kibana._async.client.utils import AsyncNamespaceClient, _quote

if TYPE_CHECKING:
    from kibana._async.client import AsyncKibana

_MARKDOWNS_HINT = (
    "The markdown library API was added in Kibana 9.6; on earlier lines put "
    "markdown in a dashboard panel (client.dashboards)."
)


class AsyncMarkdownsClient(AsyncNamespaceClient):
    """Client for the Kibana markdown library API.

    A markdown library item is a reusable dashboard panel holding Markdown text.
    The API is experimental in Kibana 9.6 and may change.

    Example:
        >>> item = await client.markdowns.create(
        ...     title="Read me", content="## Web logs\\n\\nUse the time picker to zoom in."
        ... )
    """

    def __init__(
        self,
        client: AsyncKibana,
        default_space_id: str | None = None,
        validate_spaces: bool = True,
    ) -> None:
        """Initialize the AsyncMarkdownsClient.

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
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """List markdown library items.

        ``GET /api/markdowns``

        Kibana 9.6 and later; experimental in Kibana and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            page: Page number, starting at 1.
            per_page: Results per page (at most 1000).
            query: Full-text search over the title and description
                (``simple_query_string``).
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
            "markdowns",
            _MARKDOWNS_HINT,
        )
        params: dict[str, Any] = {}
        if page is not None:
            params["page"] = page
        if per_page is not None:
            params["per_page"] = per_page
        if query is not None:
            params["query"] = query
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/markdowns", space_id)
        return await self.perform_request(
            "GET",
            path,
            params=params or None,
        )

    async def create(
        self,
        *,
        title: str,
        content: str,
        description: str | None = None,
        settings: dict[str, Any] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create a markdown library item with a server-generated id.

        ``POST /api/markdowns``

        To create or replace a markdown library item with an id you choose,
        use update.

        Kibana 9.6 and later; experimental in Kibana and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            title: Title of the markdown item.
            content: Markdown text (GitHub-flavored).
            description: Short description.
            settings: Display settings, for example
                ``{"open_links_in_new_tab": True}``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` (the markdown library
            item's fields) and ``meta`` (version, timestamps, ``managed``).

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
        if not content:
            raise ValueError("Parameter 'content' is required")
        await self._require_capability(
            "markdowns",
            _MARKDOWNS_HINT,
        )
        body: dict[str, Any] = {"title": title, "content": content}
        if description is not None:
            body["description"] = description
        if settings is not None:
            body["settings"] = settings
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/markdowns", space_id)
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
        """Get one markdown library item.

        ``GET /api/markdowns/{id}``

        Kibana 9.6 and later; experimental in Kibana and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The markdown library item identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` (the markdown library
            item's fields) and ``meta``.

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
            "markdowns",
            _MARKDOWNS_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/markdowns/{_quote(id)}", space_id)
        return await self.perform_request(
            "GET",
            path,
        )

    async def update(
        self,
        *,
        id: str,
        title: str,
        content: str,
        description: str | None = None,
        settings: dict[str, Any] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create or replace the markdown library item with the given id.

        ``PUT /api/markdowns/{id}``

        The request replaces the whole markdown library item; fields you leave
        out are reset.

        Kibana 9.6 and later; experimental in Kibana and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The markdown library item identifier.
            title: Title of the markdown item.
            content: Markdown text (GitHub-flavored).
            description: Short description.
            settings: Display settings, for example
                ``{"open_links_in_new_tab": True}``.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` and ``meta`` of the stored
            markdown library item.

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        if not title:
            raise ValueError("Parameter 'title' is required")
        if not content:
            raise ValueError("Parameter 'content' is required")
        await self._require_capability(
            "markdowns",
            _MARKDOWNS_HINT,
        )
        body: dict[str, Any] = {"title": title, "content": content}
        if description is not None:
            body["description"] = description
        if settings is not None:
            body["settings"] = settings
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/markdowns/{_quote(id)}", space_id)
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
        """Delete a markdown library item.

        ``DELETE /api/markdowns/{id}``

        Kibana 9.6 and later; experimental in Kibana and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The markdown library item identifier.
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
            "markdowns",
            _MARKDOWNS_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/markdowns/{_quote(id)}", space_id)
        return await self.perform_request(
            "DELETE",
            path,
        )
