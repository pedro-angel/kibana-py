"""Utility classes and functions for async Kibana client namespace implementations."""

from __future__ import annotations

import re
from typing import Any

from elastic_transport import ObjectApiResponse

from kibana._async.client._base import AsyncBaseClient
from kibana._compat import (
    capability_available,
    capability_lines,
    capability_proven,
)
from kibana._space_cache import SpaceValidationCache, shared_space_cache
from kibana.exceptions import KibanaVersionError, NotFoundError, SpaceNotFoundError


class AsyncNamespaceClient:
    """
    Base class for all async namespace clients (saved_objects, spaces, actions, etc.).

    Provides common functionality for making requests through the parent client,
    space support with validation and caching, and utility functions for
    parameter handling and URL encoding.
    """

    def __init__(
        self,
        client: AsyncBaseClient,
        default_space_id: str | None = None,
        validate_spaces: bool = True,
    ) -> None:
        """
        Initialize AsyncNamespaceClient with optional space support.

        :param client: Parent AsyncBaseClient instance to delegate requests to
        :param default_space_id: Optional default space ID for all operations
        :param validate_spaces: Whether to validate space existence (default: True)
        """
        self._client = client
        self._default_space_id = default_space_id
        self._validate_spaces = validate_spaces

    @property
    def _space_validation_cache(self) -> SpaceValidationCache:
        """The parent client's space cache -- borrowed, never owned.

        Resolved per use rather than captured at construction, so a namespace
        client always follows its parent's *current* cache (``options()`` hands
        a clone the original's cache after the clone has wired its namespaces).
        """
        return shared_space_cache(self._client)

    @property
    def _space_cache(self) -> dict[str, bool]:
        """Live view of the shared cache's space-existence verdicts."""
        return self._space_validation_cache.entries

    @property
    def _cache_timestamps(self) -> dict[str, float]:
        """Live view of the shared cache's verdict timestamps (monotonic)."""
        return self._space_validation_cache.timestamps

    @property
    def _cache_ttl(self) -> float:
        """Seconds a cached verdict stays valid (shared with all namespaces)."""
        return self._space_validation_cache.ttl

    @_cache_ttl.setter
    def _cache_ttl(self, value: float) -> None:
        self._space_validation_cache.ttl = value

    async def _server_version_or_none(self) -> str | None:
        """The connected server's version, or ``None`` when it cannot be read.

        Swallowing the error is the point: every caller here is deciding whether
        the client can *prove* something about the server, and "could not ask" is
        not proof. The public ``server_version()`` still raises, so a caller who
        asks directly gets the real failure.
        """
        try:
            return await self._client.server_version()
        except Exception:  # noqa: BLE001 -- see the docstring
            return None

    async def _capability_proven(self, capability: str) -> bool:
        """Whether *capability* was measured present on the connected server's line.

        Fails closed, unlike :meth:`_require_capability`: an unreadable version, or
        a line nothing was measured on (one newer than the supported set), answers
        ``False``. Use it to decide whether to *add* a version-dependent default to a
        request, never to refuse one. See :func:`kibana._compat.capability_proven`.
        """
        return capability_proven(capability, await self._server_version_or_none())

    async def _require_capability(
        self, capability: str, hint: str | None = None
    ) -> None:
        """Refuse a capability the connected Kibana does not have, before sending.

        A capability is a whole endpoint (Kibana removes public routes between
        minor lines) or a single request field one line requires and another
        rejects. Both are rows in :data:`kibana._compat.CAPABILITIES` and both
        come through here. Without it, the first returns a bare ``404`` that
        reads exactly like "you named a stream that does not exist", and the
        second a ``400`` about a field the caller did not know was contested.

        Leniency is deliberate and one-directional: the call proceeds whenever
        the client cannot *prove* it would fail -- the server version could not
        be determined, or it is off the supported set entirely. The client never
        refuses on a guess, and the server stays the authority on its own routes.

        :param capability: Key into ``CAPABILITIES``: ``"<namespace>.<method>"``,
            a bare ``"<namespace>"`` gating every method of a namespace, or a
            dotted group name (such as ``"cases.attachments"``) shared by
            several methods.
        :param hint: Optional guidance on what to use instead on this server.
        :raises KibanaVersionError: If the connected server's line is supported
            and is known not to have this capability.
        """
        version = await self._server_version_or_none()
        if not capability_available(capability, version):
            raise KibanaVersionError(
                capability, version, capability_lines(capability), hint
            )

    def _build_space_path(self, base_path: str, space_id: str | None = None) -> str:
        """
        Build space-scoped API path with validation.

        Optimized for performance:
        - Fast path for non-space-scoped operations (zero overhead)
        - Format validation only for space-scoped operations

        Note: For async clients, space existence validation must be done
        separately in async methods that call this function.

        :param base_path: Base API path (e.g., "/api/actions/connector")
        :param space_id: Optional space ID to scope the operation to
        :return: Space-scoped path or original path if no space
        :raises InvalidSpaceIdError: If space ID format is invalid
        """
        effective_space_id = (
            space_id if space_id is not None else self._default_space_id
        )

        # Fast path for non-space-scoped operations - zero overhead
        if not effective_space_id:
            return base_path

        # Space-scoped path - validate format first (fast)
        self._validate_space_id_format(effective_space_id)

        return f"/s/{effective_space_id}{base_path}"

    def _validate_space_id_format(self, space_id: str) -> None:
        """
        Validate space ID format and raise exception if invalid.

        Space IDs must be lowercase, alphanumeric, hyphens, and underscores only.

        :param space_id: Space ID to validate
        :raises InvalidSpaceIdError: If space ID format is invalid
        """
        _check_space_id_format(space_id)

    async def _maybe_validate_space(
        self,
        space_id: str | None = None,
        validate_space: bool | None = None,
    ) -> None:
        """Validate the space a call is scoped to: format first, then existence.

        Consolidates the repeated validation pattern used by async client methods,
        and is where the async tree gets the sync tree's *format-first* semantics.
        The format check runs first and unconditionally -- exactly as sync's
        ``_build_space_path`` does it -- because a malformed id is a caller bug,
        not a server verdict: it must raise ``InvalidSpaceIdError`` before any
        request goes out and before the shared space cache is read or written, so
        an id that could not name a space is never negatively cached and never
        surfaces as ``SpaceNotFoundError`` (#74).

        Callers therefore run this BEFORE ``_build_space_path`` (the PR #60
        statement order), which the sync/async parity test enforces.

        :param space_id: Explicit space ID (falls back to default_space_id)
        :param validate_space: Override for validation flag (falls back to instance setting)
        :raises InvalidSpaceIdError: If the space ID format is invalid
        :raises SpaceNotFoundError: If the space doesn't exist and validation is enabled
        """
        effective_space_id = (
            space_id if space_id is not None else self._default_space_id
        )
        if not effective_space_id:
            return  # Not space-scoped - nothing to validate

        self._validate_space_id_format(effective_space_id)

        should_validate = (
            validate_space if validate_space is not None else self._validate_spaces
        )
        if should_validate:
            await self._validate_space_exists(effective_space_id)

    async def _validate_space_exists(self, space_id: str) -> None:
        """
        Validate that a space exists, using the shared cache when possible.

        Optimized for performance:
        - Fast cache lookup with minimal overhead
        - Early returns to minimize execution path

        :param space_id: Space ID to validate
        :raises SpaceNotFoundError: If space doesn't exist
        """
        # Fast path: a live verdict from the client-wide cache, whichever
        # namespace (or space-scoped client) first paid for the lookup.
        cache = self._space_validation_cache
        cached = cache.lookup(space_id)
        if cached is not None:
            if cached:
                return  # Space exists and cache is valid - fast path
            raise SpaceNotFoundError(space_id)

        # Cache miss or expired - validate with API. Snapshot the generation
        # BEFORE asking: if an invalidation (a spaces.create/delete, say) lands
        # while this lookup is in flight, our answer is older than it and must
        # not overwrite it.
        generation = cache.generation
        try:
            # Use the spaces client to check if space exists
            spaces_client = getattr(self._client, "spaces", None)
            if not spaces_client:
                return  # No spaces client available, skip validation

            await spaces_client.get(id=space_id)
            # Space exists - cache the result
            cache.remember(space_id, True, generation=generation)
        except NotFoundError:
            # The space genuinely does not exist (404): cache the negative result
            # so repeated calls fast-path, and surface it as SpaceNotFoundError.
            # Any OTHER error (auth, network, serialization) propagates WITHOUT
            # negatively caching -- a transient failure must not pin the space as
            # "missing" for the cache TTL.
            cache.remember(space_id, False, generation=generation)
            raise SpaceNotFoundError(space_id) from None

    def _clear_space_cache(self, space_id: str | None = None) -> None:
        """
        Clear the shared space cache for a specific space or all spaces.

        Affects every namespace client of this Kibana client, since they all
        share one cache.

        :param space_id: Optional specific space ID to clear from cache.
                        If None, clears entire cache.
        """
        self._space_validation_cache.invalidate(space_id)

    async def perform_request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        body: dict[str, Any] | None = None,
    ) -> ObjectApiResponse[Any]:
        """
        Perform an async HTTP request via the parent client with space context enhancement.

        :param method: HTTP method (GET, POST, PUT, DELETE, etc.)
        :param path: API endpoint path
        :param params: Query parameters
        :param headers: Request headers
        :param body: Request body
        :return: API response
        :raises ApiError: If the API returns an error response (enhanced with space context)
        """
        try:
            return await self._client.perform_request(
                method=method,
                path=path,
                params=params,
                headers=headers,
                body=body,
            )
        except Exception as e:
            # Enhance error with space context if this is a space-scoped request
            enhanced_error = self._enhance_error_with_space_context(e, path)
            raise enhanced_error

    def _enhance_error_with_space_context(
        self, error: Exception, path: str
    ) -> Exception:
        """
        Add space context to error messages for debugging.

        :param error: Original exception
        :param path: API path that was requested
        :return: Enhanced exception with space context
        """
        # Extract space ID from path if it's space-scoped
        space_id = self._extract_space_id_from_path(path)

        if space_id and hasattr(error, "message"):
            # Enhance the error message with space context
            original_message = error.message
            error.message = f"[Space: {space_id}] {original_message}"

            # Also add space context to the string representation
            error.args = (f"[Space: {space_id}] {error.args[0]}",) + error.args[1:]

        return error

    def _extract_space_id_from_path(self, path: str) -> str | None:
        """
        Extract space ID from a space-scoped API path.

        :param path: API path (e.g., "/s/marketing/api/actions/connector")
        :return: Space ID if path is space-scoped, None otherwise
        """
        # Match space-scoped paths like "/s/{space_id}/api/..."
        match = re.match(r"^/s/([^/]+)/", path)
        return match.group(1) if match else None


# Import utility functions from sync version
from kibana._sync.client.utils import _check_space_id_format, _quote  # noqa: F401

__all__ = [
    "AsyncNamespaceClient",
    "_quote",
]
