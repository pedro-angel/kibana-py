"""Kibana data views v2 API client."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from elastic_transport import ObjectApiResponse

from kibana._async.client.utils import AsyncNamespaceClient, _quote

if TYPE_CHECKING:
    from kibana._async.client import AsyncKibana

_DATA_VIEWS_V2_HINT = (
    "The data views v2 API was added in Kibana 9.6; on earlier lines use "
    "client.data_views."
)


class AsyncDataViewsV2Client(AsyncNamespaceClient):
    """Client for the Kibana data views v2 API.

    Kibana 9.6 added a second data views API with a flatter, snake_case data
    model (``index_pattern``, ``time_field``, ``field_settings``). It manages the
    same data views as :attr:`Kibana.data_views`, which stays available and still
    covers runtime fields, the default data view and reference swaps.

    Example:
        >>> view = await client.data_views_v2.create(
        ...     index_pattern="logs-*", name="Web logs", time_field="@timestamp"
        ... )
        >>> await client.data_views_v2.get(id=view.body["id"])
    """

    def __init__(
        self,
        client: AsyncKibana,
        default_space_id: str | None = None,
        validate_spaces: bool = True,
    ) -> None:
        """Initialize the AsyncDataViewsV2Client.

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
        """List data views.

        ``GET /api/data_views/v2``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            page: Page number, starting at 1.
            per_page: Results per page (at most 1000).
            query: Search over the data view name and index pattern.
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
            "data_views_v2",
            _DATA_VIEWS_V2_HINT,
        )
        params: dict[str, Any] = {}
        if page is not None:
            params["page"] = page
        if per_page is not None:
            params["per_page"] = per_page
        if query is not None:
            params["query"] = query
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/data_views/v2", space_id)
        return await self.perform_request(
            "GET",
            path,
            params=params or None,
        )

    async def create(
        self,
        *,
        index_pattern: str,
        name: str | None = None,
        time_field: str | None = None,
        allow_hidden_indices: bool | None = None,
        field_filters: list[str] | None = None,
        field_settings: dict[str, Any] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create a data view with a server-generated id.

        ``POST /api/data_views/v2``

        To create or replace a data view with an id you choose, use update.

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            index_pattern: Index expression to read from, for example
                ``"logs-*"``.
            name: Display name of the data view.
            time_field: Time field used for time filtering, for example
                ``"@timestamp"``.
            allow_hidden_indices: Whether the pattern may match hidden
                indices.
            field_filters: Fields to leave out when fetching documents
                (wildcards allowed).
            field_settings: Per-field settings keyed by field name: label,
                description, format, popularity, or a runtime field definition.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` (the data view's fields)
            and ``meta`` (version, timestamps, ``managed``).

        Raises:
            KibanaVersionError: If the connected Kibana is a supported line
                without this API (it was added in Kibana 9.6).
            ValueError: If a required parameter is empty.
            ConflictError: If a data view with the same name already exists.
            BadRequestError: If Kibana rejects the request.
            AuthenticationException: If authentication fails.
            AuthorizationException: If insufficient privileges.
        """
        if not index_pattern:
            raise ValueError("Parameter 'index_pattern' is required")
        await self._require_capability(
            "data_views_v2",
            _DATA_VIEWS_V2_HINT,
        )
        body: dict[str, Any] = {"index_pattern": index_pattern}
        if name is not None:
            body["name"] = name
        if time_field is not None:
            body["time_field"] = time_field
        if allow_hidden_indices is not None:
            body["allow_hidden_indices"] = allow_hidden_indices
        if field_filters is not None:
            body["field_filters"] = field_filters
        if field_settings is not None:
            body["field_settings"] = field_settings
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path("/api/data_views/v2", space_id)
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
        """Get one data view.

        ``GET /api/data_views/v2/{id}``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The data view identifier.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` (the data view's fields)
            and ``meta``.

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
            "data_views_v2",
            _DATA_VIEWS_V2_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/data_views/v2/{_quote(id)}", space_id)
        return await self.perform_request(
            "GET",
            path,
        )

    async def update(
        self,
        *,
        id: str,
        index_pattern: str,
        name: str | None = None,
        time_field: str | None = None,
        allow_hidden_indices: bool | None = None,
        field_filters: list[str] | None = None,
        field_settings: dict[str, Any] | None = None,
        space_id: str | None = None,
        validate_spaces: bool | None = None,
    ) -> ObjectApiResponse[Any]:
        """Create or replace the data view with the given id.

        ``PUT /api/data_views/v2/{id}``

        The request replaces the whole data view; fields you leave out are
        reset.

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The data view identifier.
            index_pattern: Index expression to read from, for example
                ``"logs-*"``.
            name: Display name of the data view.
            time_field: Time field used for time filtering, for example
                ``"@timestamp"``.
            allow_hidden_indices: Whether the pattern may match hidden
                indices.
            field_filters: Fields to leave out when fetching documents
                (wildcards allowed).
            field_settings: Per-field settings keyed by field name: label,
                description, format, popularity, or a runtime field definition.
            space_id: Optional space ID to scope the operation to.
            validate_spaces: Override space validation setting for this
                operation.

        Returns:
            ObjectApiResponse with ``id``, ``data`` and ``meta`` of the stored
            data view.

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
        if not index_pattern:
            raise ValueError("Parameter 'index_pattern' is required")
        await self._require_capability(
            "data_views_v2",
            _DATA_VIEWS_V2_HINT,
        )
        body: dict[str, Any] = {"index_pattern": index_pattern}
        if name is not None:
            body["name"] = name
        if time_field is not None:
            body["time_field"] = time_field
        if allow_hidden_indices is not None:
            body["allow_hidden_indices"] = allow_hidden_indices
        if field_filters is not None:
            body["field_filters"] = field_filters
        if field_settings is not None:
            body["field_settings"] = field_settings
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/data_views/v2/{_quote(id)}", space_id)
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
        """Delete a data view.

        ``DELETE /api/data_views/v2/{id}``

        Kibana 9.6 and later; generally available and usable on a Basic
        license. On a supported line without it (9.5) the call is refused with
        KibanaVersionError before anything is sent.

        Args:
            id: The data view identifier.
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
            "data_views_v2",
            _DATA_VIEWS_V2_HINT,
        )
        await self._maybe_validate_space(space_id, validate_spaces)
        path = self._build_space_path(f"/api/data_views/v2/{_quote(id)}", space_id)
        return await self.perform_request(
            "DELETE",
            path,
        )
