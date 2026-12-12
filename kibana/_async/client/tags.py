"""Kibana tags API client."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from elastic_transport import ObjectApiResponse

from kibana._async.client.utils import AsyncNamespaceClient, _quote

if TYPE_CHECKING:
    from kibana._async.client import AsyncKibana


class AsyncTagsClient(AsyncNamespaceClient):
    """Client for the Kibana tags API.

    Tags label saved objects such as dashboards, visualizations, Discover
    sessions and library items. Kibana 9.5 added this API so tags can be managed
    without the saved objects API. It is experimental and may change.

    Example:
        >>> tag = await client.tags.create(name="Security", color="#F04E98")
        >>> await client.tags.get_all(query="Security")
    """

    def __init__(
        self,
        client: AsyncKibana,
        default_space_id: str | None = None,
        validate_spaces: bool = True,
    ) -> None:
        """Initialize the AsyncTagsClient.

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
        query: str | None = None,
        page: int | None = None,
        per_page: int | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """List tags.

        ``GET /api/tags``

        Kibana 9.5 and later; experimental in Kibana and usable on a Basic
        license.

        Args:
            query: Search over tag names and descriptions.
            page: Page number, starting at 1.
            per_page: Results per page.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``data`` (one entry per item: ``id``, a
            summary under ``data``, and ``meta``) and ``meta`` (``page``,
            ``per_page``, ``total``).

        Raises:
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        params: dict[str, Any] = {}
        if query is not None:
            params["query"] = query
        if page is not None:
            params["page"] = page
        if per_page is not None:
            params["per_page"] = per_page
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/tags", space_id)
        return await self.perform_request(
            "GET",
            path,
            params=params or None,
        )

    async def create(
        self,
        *,
        name: str,
        color: str | None = None,
        description: str | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create a tag with a server-generated id.

        ``POST /api/tags``

        To create or replace a tag with an id you choose, use update.

        Kibana 9.5 and later; experimental in Kibana and usable on a Basic
        license.

        Args:
            name: Display name of the tag.
            color: Hex color such as ``"#772299"``; Kibana picks one when
                omitted.
            description: Description.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` (the tag's fields) and
            ``meta`` (version, timestamps, ``managed``).

        Raises:
            ValueError: If a required parameter is empty.
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not name:
            raise ValueError("Parameter 'name' is required")
        body: dict[str, Any] = {"name": name}
        if color is not None:
            body["color"] = color
        if description is not None:
            body["description"] = description
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/tags", space_id)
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
        """Get one tag.

        ``GET /api/tags/{id}``

        Kibana 9.5 and later; experimental in Kibana and usable on a Basic
        license.

        Args:
            id: The tag identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` (the tag's fields) and
            ``meta``.

        Raises:
            ValueError: If a required parameter is empty.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/tags/{_quote(id)}", space_id)
        return await self.perform_request(
            "GET",
            path,
        )

    async def update(
        self,
        *,
        id: str,
        name: str,
        color: str | None = None,
        description: str | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create or replace the tag with the given id.

        ``PUT /api/tags/{id}``

        The request replaces the whole tag; fields you leave out are reset.

        Kibana 9.5 and later; experimental in Kibana and usable on a Basic
        license.

        Args:
            id: The tag identifier.
            name: Display name of the tag.
            color: Hex color such as ``"#772299"``; Kibana picks one when
                omitted.
            description: Description.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` and ``meta`` of the stored
            tag.

        Raises:
            ValueError: If a required parameter is empty.
            ConflictError: If the change conflicts with the current state
                (HTTP 409).
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        if not name:
            raise ValueError("Parameter 'name' is required")
        body: dict[str, Any] = {"name": name}
        if color is not None:
            body["color"] = color
        if description is not None:
            body["description"] = description
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/tags/{_quote(id)}", space_id)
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
        """Delete a tag.

        ``DELETE /api/tags/{id}``

        Kibana 9.5 and later; experimental in Kibana and usable on a Basic
        license.

        Args:
            id: The tag identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with an empty body (HTTP 204).

        Raises:
            ValueError: If a required parameter is empty.
            NotFoundError: If the resource does not exist.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not id:
            raise ValueError("Parameter 'id' is required")
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/tags/{_quote(id)}", space_id)
        return await self.perform_request(
            "DELETE",
            path,
        )
