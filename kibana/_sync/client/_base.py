"""Base client implementation for Kibana."""

from __future__ import annotations

import base64
import json
import logging
from collections.abc import Mapping
from typing import Any, Self
from urllib.parse import urlencode

from elastic_transport import (
    ApiResponse,
    BinaryApiResponse,
    HttpHeaders,
    ListApiResponse,
    ObjectApiResponse,
    TextApiResponse,
    Transport,
    TransportApiResponse,
)

from kibana._compat import ServerVersionCache
from kibana._space_cache import SpaceValidationCache
from kibana.exceptions import HTTP_EXCEPTIONS, ApiError, translate_transport_errors
from kibana.observability import KibanaInstrumentor, span_context

# Set up logger
logger = logging.getLogger("kibana")


# Sentinel value for default parameters
class DefaultType:
    """Sentinel class for default parameter values."""

    pass


DEFAULT = DefaultType()


def _redact_sensitive_headers(headers: dict[str, str]) -> dict[str, str]:
    """
    Redact sensitive information from headers for logging.

    :param headers: Original headers dictionary
    :return: Headers with sensitive values redacted
    """
    sensitive_keys = {
        "authorization",
        "x-api-key",
        "api-key",
        "x-elastic-api-key",
    }

    redacted = {}
    for key, value in headers.items():
        key_lower = key.lower()
        if key_lower in sensitive_keys:
            # Redact the value but show the auth type
            if value.startswith("ApiKey "):
                redacted[key] = "ApiKey [REDACTED]"
            elif value.startswith("Basic "):
                redacted[key] = "Basic [REDACTED]"
            elif value.startswith("Bearer "):
                redacted[key] = "Bearer [REDACTED]"
            else:
                redacted[key] = "[REDACTED]"
        else:
            redacted[key] = value

    return redacted


_SENSITIVE_BODY_KEYS = {"secrets", "secret", "password", "token", "api_key", "apikey"}

# Shared by both recursion axes below (dict values and list/tuple elements).
# Without a cap, a pathologically deep body raises RecursionError out of
# perform_request the moment DEBUG logging is enabled -- a caller's oversized
# or adversarial payload must not be able to abort the request just because
# it was being logged. Past this many levels, recursion stops and the
# placeholder below takes the nested value's place instead.
_MAX_REDACTION_DEPTH = 20
_REDACTION_DEPTH_LIMIT_PLACEHOLDER = "<redaction depth limit>"


def _redact_body_secrets(body: dict[str, Any], _depth: int = 0) -> dict[str, Any]:
    """
    Redact sensitive fields from a request body for safe logging.

    Connector creation/update payloads often contain a ``secrets`` dict with
    credentials (webhook URLs, passwords, API tokens, etc.), sometimes nested
    inside a list (e.g. ``{"connectors": [{"secrets": {...}}]}``). This helper
    produces a deep copy with those fields replaced by ``[REDACTED]``, never
    mutating the caller's original body.

    Fidelity policy (shared with :func:`_redact_body_secrets_sequence`): the
    redacted copy exists only for safe logging, never to round-trip the
    caller's exact type back to them, so a nested dict -- ``OrderedDict`` or
    any other mapping subclass included -- always redacts to a plain
    ``dict``, regardless of the original's type. See that function's
    docstring for why the list/tuple axis makes the equivalent choice.

    :param body: Original request body dictionary
    :param _depth: Internal recursion-depth counter (do not pass explicitly);
        see ``_MAX_REDACTION_DEPTH``.
    :return: Copy of the body with sensitive values redacted
    """
    redacted: dict[str, Any] = {}
    for key, value in body.items():
        if key.lower() in _SENSITIVE_BODY_KEYS:
            redacted[key] = "[REDACTED]"
        else:
            redacted[key] = _redact_nested_body_value(value, _depth)
    return redacted


def _redact_body_secrets_sequence(
    values: list[Any] | tuple[Any, ...], _depth: int = 0
) -> list[Any] | tuple[Any, ...]:
    """
    Redact sensitive fields from the elements of a list or tuple.

    List/tuple elements have no key of their own to check against
    ``_SENSITIVE_BODY_KEYS``, so only container elements recurse (dicts via
    :func:`_redact_body_secrets`, nested lists/tuples via this function);
    scalar elements pass through unchanged.

    Fidelity policy (shared with :func:`_redact_body_secrets`): the redacted
    copy exists only for safe logging, so it always normalizes to a **plain**
    ``list`` or ``tuple`` -- never the caller's exact subclass. A namedtuple
    or other tuple subclass is deliberately not reconstructed: calling
    ``type(values)(redacted_elements)`` positionally crashes for any
    namedtuple with more than one field (``TypeError: missing N required
    positional arguments``) and silently corrupts a single-field one (the
    whole element list is accepted as that one field's value, wrapping a
    scalar in a list). Preserving the exact container type is out of scope
    for a log-only copy; only ``list`` vs. ``tuple`` (never mutated in
    place either way) is kept.

    :param values: Original list or tuple of body values
    :param _depth: Internal recursion-depth counter (do not pass explicitly);
        see ``_MAX_REDACTION_DEPTH``.
    :return: Plain ``list``/``tuple`` copy of ``values`` with any nested
        sensitive values redacted
    """
    redacted_elements = [_redact_nested_body_value(v, _depth) for v in values]
    return tuple(redacted_elements) if isinstance(values, tuple) else redacted_elements


def _redact_nested_body_value(value: Any, _depth: int) -> Any:
    """
    Redact a value nested one level inside a dict or list/tuple.

    Dispatches to :func:`_redact_body_secrets` for a dict, to
    :func:`_redact_body_secrets_sequence` for a list/tuple, and passes any
    scalar through unchanged -- scalars never recurse, so the depth cap does
    not apply to them. Enforces ``_MAX_REDACTION_DEPTH`` once, ahead of the
    dict-vs-list/tuple dispatch, for both container branches: once
    ``_depth`` reaches the cap, the container is replaced with
    ``_REDACTION_DEPTH_LIMIT_PLACEHOLDER`` instead of being recursed into
    further, so a pathologically deep body fails closed (a placeholder in
    the log) rather than raising ``RecursionError``.

    :param value: A single dict value or list/tuple element to redact
    :param _depth: Current recursion depth (the depth of ``value`` itself,
        i.e. how many dict/list/tuple levels were already unwrapped to
        reach it)
    :return: The redacted value, unchanged for a scalar
    """
    if isinstance(value, (dict, list, tuple)) and _depth >= _MAX_REDACTION_DEPTH:
        return _REDACTION_DEPTH_LIMIT_PLACEHOLDER
    if isinstance(value, dict):
        return _redact_body_secrets(value, _depth + 1)
    if isinstance(value, (list, tuple)):
        return _redact_body_secrets_sequence(value, _depth + 1)
    return value


_RESPONSE_LOG_MAX_CHARS = 500
_RESPONSE_LOG_TRUNCATION_SUFFIX = "... [truncated]"


def _format_response_body_for_log(body: Any) -> str:
    """
    Render a response body for DEBUG logging, redacted and length-capped.

    Response bodies were logged as a bare ``str(body)`` until GitHub #102, so
    every secret a Kibana endpoint echoed back arrived in the log in
    cleartext -- ``saved_objects.bulk_create`` returns the objects it just
    created, attributes included, which is exactly the credential the caller
    had sent. The request side had been redacted since #78/#92; this routes
    the response side through the same machinery.

    **Redaction happens on the object, before rendering.** Truncating first
    and scrubbing the resulting string cannot work -- ``_redact_body_secrets``
    walks structure, not text -- and would emit the first
    ``_RESPONSE_LOG_MAX_CHARS`` characters verbatim, secrets included.

    Dispatch mirrors the request side: mappings and sequences recurse through
    the shared traversal (depth cap and fidelity policy included), and an
    opaque ``bytes`` body reports its length instead of its content, since
    there is no structure to redact and an export endpoint can return NDJSON
    carrying credentials. Anything else (notably a ``str`` body from
    ``TextApiResponse``) renders as before: it has no fields to redact, and
    the length cap still applies.

    :param body: Parsed response body, as wrapped by :func:`wrap_api_response`
    :return: Log-safe rendering, truncated past ``_RESPONSE_LOG_MAX_CHARS``
    """
    if isinstance(body, dict):
        rendered = str(_redact_body_secrets(body))
    elif isinstance(body, (list, tuple)):
        rendered = str(_redact_body_secrets_sequence(body))
    elif isinstance(body, (bytes, bytearray)):
        return f"<{len(body)} raw bytes>"
    else:
        rendered = str(body)

    if len(rendered) > _RESPONSE_LOG_MAX_CHARS:
        rendered = rendered[:_RESPONSE_LOG_MAX_CHARS] + _RESPONSE_LOG_TRUNCATION_SUFFIX
    return rendered


def encode_query_params(params: Mapping[str, Any]) -> str:
    """Encode query parameters the way Kibana expects.

    Kibana's HTTP layer (``@kbn/config-schema``) requires:

    - booleans as lowercase ``true``/``false`` (Python's default ``str(True)``
      produces ``True``, which fails schema validation),
    - array-valued parameters as repeated keys (``type=a&type=b``),
    - object-valued parameters as JSON strings (e.g. ``has_reference``).

    :param params: Query parameters (values may be scalars, lists/tuples, or dicts)
    :return: URL-encoded query string
    """

    def _normalize(value: Any) -> Any:
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, Mapping):
            return json.dumps(value, separators=(",", ":"))
        return value

    normalized: dict[str, Any] = {}
    for key, value in params.items():
        if isinstance(value, (list, tuple)):
            normalized[key] = [_normalize(v) for v in value]
        else:
            normalized[key] = _normalize(value)

    return urlencode(normalized, doseq=True)


def wrap_api_response(response: TransportApiResponse) -> ApiResponse[Any]:
    """Wrap a raw transport response into the right ``ApiResponse`` subclass.

    ``Transport.perform_request`` returns a plain ``TransportApiResponse``
    named tuple. Kibana client methods promise ``ObjectApiResponse``-style
    objects that support ``resp["key"]``/iteration, so the body type picks
    the matching wrapper (JSON object, JSON array, text, or raw bytes).

    :param response: Raw response from elastic-transport
    :return: Typed ApiResponse wrapper around the same body and metadata
    """
    body = response.body
    if isinstance(body, list):
        return ListApiResponse(body=body, meta=response.meta)
    if isinstance(body, str):
        return TextApiResponse(body=body, meta=response.meta)
    if isinstance(body, bytes):
        return BinaryApiResponse(body=body, meta=response.meta)
    if body is None:
        return ObjectApiResponse(body={}, meta=response.meta)
    return ObjectApiResponse(body=body, meta=response.meta)


def extract_error_message(body: Any) -> str:
    """Extract the most useful error message from a Kibana error body.

    Kibana errors are typically Boom-style objects like
    ``{"statusCode": 400, "error": "Bad Request", "message": "<details>"}``
    where ``error`` is just the generic HTTP reason phrase. The detailed
    ``message`` field is preferred; ``error`` is only used as a fallback.

    :param body: Response body
    :return: Error message string
    """
    if isinstance(body, dict):
        message = body.get("message")
        if isinstance(message, str) and message:
            return message

        error = body.get("error")
        if isinstance(error, dict):
            # Elasticsearch-style nested error objects
            nested_message = error.get("message") or error.get("reason")
            if isinstance(nested_message, str) and nested_message:
                return nested_message
        elif isinstance(error, str) and error:
            return error

    # Fallback to generic message
    return f"API error occurred: {body}"


def resolve_auth_headers(
    *,
    api_key: str | tuple[str, str] | None = None,
    basic_auth: tuple[str, str] | None = None,
    bearer_auth: str | None = None,
) -> dict[str, str]:
    """Resolve authentication credentials to HTTP headers.

    Converts authentication credentials into the appropriate HTTP Authorization
    header format. Supports three authentication methods with the following
    precedence: API key > Basic auth > Bearer token.

    Args:
        api_key: API key for authentication. Can be:
            - String: Base64-encoded API key (e.g., "VnVhQ2ZHY0JDZGJrU...")
            - Tuple: (id, api_key) which will be encoded as "id:api_key"
        basic_auth: Basic authentication credentials as (username, password)
            tuple. Will be base64-encoded automatically.
        bearer_auth: Bearer token string for JWT or OAuth authentication.

    Returns:
        Dictionary containing the Authorization header. Empty dict if no
        authentication credentials are provided.

    Example:
        >>> # API key as string
        >>> headers = resolve_auth_headers(api_key="VnVhQ2ZHY0JDZGJrU...")
        >>> print(headers)
        {'authorization': 'ApiKey VnVhQ2ZHY0JDZGJrU...'}
        >>>
        >>> # API key as tuple
        >>> headers = resolve_auth_headers(api_key=("my-id", "my-secret"))
        >>> print(headers)
        {'authorization': 'ApiKey bXktaWQ6bXktc2VjcmV0'}
        >>>
        >>> # Basic authentication
        >>> headers = resolve_auth_headers(basic_auth=("admin", "password"))
        >>> print(headers)
        {'authorization': 'Basic YWRtaW46cGFzc3dvcmQ='}
        >>>
        >>> # Bearer token
        >>> headers = resolve_auth_headers(bearer_auth="eyJhbGciOiJIUzI1...")
        >>> print(headers)
        {'authorization': 'Bearer eyJhbGciOiJIUzI1...'}
    """
    headers = {}

    # API key takes precedence
    if api_key is not None:
        if isinstance(api_key, tuple):
            # Tuple format: (id, api_key)
            api_key_id, api_key_secret = api_key
            api_key_str = f"{api_key_id}:{api_key_secret}"
            encoded = base64.b64encode(api_key_str.encode()).decode()
            headers["authorization"] = f"ApiKey {encoded}"
        else:
            # String format: already base64 encoded
            headers["authorization"] = f"ApiKey {api_key}"
    elif basic_auth is not None:
        # Basic authentication
        username, password = basic_auth
        credentials = f"{username}:{password}"
        encoded = base64.b64encode(credentials.encode()).decode()
        headers["authorization"] = f"Basic {encoded}"
    elif bearer_auth is not None:
        # Bearer token
        headers["authorization"] = f"Bearer {bearer_auth}"

    return headers


class BaseClient:
    """Base client class for Kibana and AsyncKibana.

    Provides common functionality for making requests, handling responses,
    and managing client options. This class is not meant to be instantiated
    directly; use Kibana or AsyncKibana instead.

    The BaseClient handles:
    - HTTP request execution via elastic-transport
    - Authentication header resolution (API key, basic auth, bearer token)
    - Response processing and error handling
    - Per-request configuration via the options() method

    Attributes:
        _transport: The elastic-transport Transport instance for HTTP requests.
        _headers: HTTP headers to include in requests.
        _api_key: API key for authentication (string or tuple).
        _basic_auth: Basic authentication credentials (username, password).
        _bearer_auth: Bearer token for authentication.
        _request_timeout: Request timeout in seconds.
        _custom_headers: Custom headers to include in all requests.
    """

    def __init__(self, _transport: Transport) -> None:
        """Initialize BaseClient with a transport instance.

        Args:
            _transport: Transport instance from elastic-transport for making
                HTTP requests to Kibana.

        Example:
            >>> from elastic_transport import Transport
            >>> transport = Transport(["http://localhost:5601"])
            >>> client = BaseClient(_transport=transport)
        """
        self._transport = _transport
        self._headers = HttpHeaders()
        self._api_key: str | tuple[str, str] | None = None
        self._basic_auth: tuple[str, str] | None = None
        self._bearer_auth: str | None = None
        self._request_timeout: float | None = None
        self._custom_headers: Mapping[str, str] | None = None
        self._rate_limiter: Any | None = None
        # One space-existence cache for the whole client: every namespace client
        # borrows it, and SpacesClient invalidates it (see kibana._space_cache).
        self._space_validation_cache = SpaceValidationCache()
        # Resolved-once holder for the server's version string, shared with every
        # options() clone. Populated lazily by server_version(); nothing queries
        # /api/status until something actually asks.
        self._server_version_cache = ServerVersionCache()

    def server_version(self) -> str | None:
        """The Kibana version this client is connected to.

        Reads ``version.number`` from ``GET /api/status`` the first time it is
        asked and caches the answer for the client's lifetime (and for every
        clone ``options()`` makes of it -- same server, same version). Callers
        that never ask, and calls that do not need it, pay nothing.

        Returns:
            The version string Kibana reports, e.g. ``"9.5.2"``, or ``None``
            when the server answers without one.

        Raises:
            ApiError: If ``/api/status`` rejects the request (bad credentials,
                for instance). The failure is not cached, so a later call can
                still succeed. Internal capability checks swallow this and let
                the endpoint answer for itself -- see
                :meth:`~kibana._sync.client.utils.NamespaceClient._require_capability`.

        Example:
            >>> client.server_version()
            '9.5.2'
            >>> from kibana import is_supported
            >>> is_supported(client.server_version())
            True
        """
        cache = self._server_version_cache
        if not cache.resolved:
            body = self.perform_request("GET", "/api/status").body
            value = None
            if isinstance(body, dict):
                version = body.get("version")
                if isinstance(version, dict):
                    number = version.get("number")
                    if isinstance(number, str):
                        value = number
            cache.value = value
            cache.resolved = True
        return cache.value

    def options(
        self,
        *,
        api_key: DefaultType | str | tuple[str, str] = DEFAULT,
        basic_auth: DefaultType | tuple[str, str] = DEFAULT,
        bearer_auth: DefaultType | str = DEFAULT,
        headers: DefaultType | Mapping[str, str] = DEFAULT,
        request_timeout: DefaultType | float = DEFAULT,
    ) -> Self:
        """Create a new client instance with modified options.

        This method allows per-request configuration without changing the
        original client's options. It creates a shallow copy with updated
        settings, enabling different authentication or configuration for
        specific requests.

        The copy is not fully independent: it keeps the original's transport
        and shares its space-validation cache, so a space verdict cached (or
        invalidated) through either client is seen by both. That cache is
        deliberately NOT scoped per identity -- it records whether a space
        *exists*, not what a caller may do with it, and every request is still
        authorized by Kibana on its own credentials. The only visible
        consequence is that a clone whose credentials cannot see a space may
        get the endpoint's own 403/404 for a space-scoped call instead of this
        client's pre-flight ``SpaceNotFoundError``.

        Args:
            api_key: API key for authentication. Can be:
                - String: Base64-encoded API key
                - Tuple: (id, api_key) to be encoded automatically
                If provided, takes precedence over other auth methods.
            basic_auth: Basic authentication credentials as (username, password)
                tuple. Used if api_key is not provided.
            bearer_auth: Bearer token string for authentication. Used if neither
                api_key nor basic_auth is provided.
            headers: Custom HTTP headers to include in requests. These will be
                merged with default headers.
            request_timeout: Request timeout in seconds. Overrides the default
                timeout for this client instance.

        Returns:
            A new BaseClient instance with the specified options applied. The
            original client's options are unchanged (its space-validation cache
            is shared, as described above).

        Example:
            >>> # Create client with default auth
            >>> client = Kibana("http://localhost:5601", api_key="default_key")
            >>>
            >>> # Make a request with different auth
            >>> special_client = client.options(api_key="special_key")
            >>> response = special_client.connectors.get_all()
            >>>
            >>> # Original client still uses default auth
            >>> response = client.connectors.get_all()
            >>>
            >>> # Use custom headers for a single request
            >>> custom_client = client.options(
            ...     headers={"X-Custom-Header": "value"},
            ...     request_timeout=30.0
            ... )
        """
        # Create a new instance with the same transport
        new_client = self.__class__(_transport=self._transport)

        # Copy existing settings
        new_client._api_key = self._api_key
        new_client._basic_auth = self._basic_auth
        new_client._bearer_auth = self._bearer_auth
        new_client._request_timeout = self._request_timeout
        new_client._custom_headers = self._custom_headers
        new_client._rate_limiter = self._rate_limiter
        # Same server, so the same space-existence facts: share the cache object
        # (not a copy) so a verdict or an invalidation on either client is seen
        # by both. Namespace clients read it through their parent, so the clone's
        # already-wired namespaces pick this up. Sharing across differing
        # credentials is intended: existence is not a per-identity fact, and the
        # endpoint still authorizes every request (see the docstring).
        new_client._space_validation_cache = self._space_validation_cache
        # Same server, so the same version: share the holder rather than making
        # the clone re-query /api/status.
        new_client._server_version_cache = self._server_version_cache

        # Apply new options if provided
        if not isinstance(api_key, DefaultType):
            new_client._api_key = api_key
        if not isinstance(basic_auth, DefaultType):
            new_client._basic_auth = basic_auth
        if not isinstance(bearer_auth, DefaultType):
            new_client._bearer_auth = bearer_auth
        if not isinstance(headers, DefaultType):
            new_client._custom_headers = headers
        if not isinstance(request_timeout, DefaultType):
            new_client._request_timeout = request_timeout

        return new_client

    def perform_request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        body: Any | None = None,
    ) -> ObjectApiResponse[Any]:
        """Perform an HTTP request to Kibana.

        This method handles the complete request lifecycle including:
        - Building authentication headers
        - Adding required Kibana headers (kbn-xsrf, content-type)
        - Creating OpenTelemetry spans for observability
        - Executing the request via elastic-transport
        - Processing the response and handling errors

        Args:
            method: HTTP method to use (GET, POST, PUT, DELETE, PATCH, etc.).
            path: API endpoint path starting with / (e.g., "/api/status").
            params: Optional query parameters as a dictionary. Will be URL-encoded
                and appended to the path (booleans become ``true``/``false``,
                lists become repeated keys, dicts become JSON strings).
            headers: Optional HTTP headers to include in the request. These will
                be merged with authentication and default headers.
            body: Optional request body. Dicts and lists are JSON-serialized
                automatically; ``str``/``bytes`` bodies are sent as-is (set an
                explicit ``content-type`` header for NDJSON or multipart payloads).

        Returns:
            ObjectApiResponse containing the parsed JSON response body and
            metadata about the request/response.

        Raises:
            BadRequestError: If the request is malformed (400).
            AuthenticationException: If authentication fails (401).
            AuthorizationException: If insufficient privileges (403).
            NotFoundError: If the resource is not found (404).
            ConflictError: If there's a conflict (409).
            ApiError: For other API errors (4xx, 5xx status codes).
            TransportError: For connection or transport-level errors.

        Example:
            >>> # Simple GET request
            >>> response = client.perform_request("GET", "/api/status")
            >>> print(response.body["status"]["overall"]["level"])
            >>>
            >>> # POST request with body
            >>> response = client.perform_request(
            ...     "POST",
            ...     "/api/actions/connector",
            ...     body={
            ...         "name": "My Webhook",
            ...         "connector_type_id": ".webhook",
            ...         "config": {"url": "https://example.com"}
            ...     }
            ... )
            >>>
            >>> # Request with query parameters
            >>> response = client.perform_request(
            ...     "GET",
            ...     "/api/saved_objects/_find",
            ...     params={"type": "dashboard", "per_page": 10}
            ... )
        """
        # Build headers
        request_headers = {}

        # Apply rate limiting if configured
        if self._rate_limiter is not None:
            self._rate_limiter.acquire()

        # Add Content-Type header if body is present
        if body is not None:
            request_headers["content-type"] = "application/json"

        # Add kbn-xsrf header for non-GET requests (Kibana CSRF protection)
        if method.upper() != "GET":
            request_headers["kbn-xsrf"] = "true"

        # Add authentication headers
        auth_headers = resolve_auth_headers(
            api_key=self._api_key,
            basic_auth=self._basic_auth,
            bearer_auth=self._bearer_auth,
        )
        request_headers.update(auth_headers)

        # Add custom headers from options
        if self._custom_headers:
            request_headers.update(self._custom_headers)

        # Add per-request headers (these can override Content-Type if needed)
        if headers:
            request_headers.update(headers)

        # Build target URL with query parameters
        target = path
        if params:
            target = f"{path}?{encode_query_params(params)}"

        # Log request details at DEBUG level with redacted headers
        if logger.isEnabledFor(logging.DEBUG):
            redacted_headers = _redact_sensitive_headers(request_headers)
            logger.debug(
                "Making %s request to %s with headers: %s",
                method,
                target,
                redacted_headers,
            )
            if isinstance(body, dict):
                logger.debug("Request body: %s", _redact_body_secrets(body))
            elif isinstance(body, (list, tuple)):
                logger.debug("Request body: %s", _redact_body_secrets_sequence(body))
            elif body is not None:
                logger.debug("Request body: <%d raw bytes>", len(body))

        # Build span attributes using OTel semantic conventions
        instrumentor = KibanaInstrumentor.get_instance()
        span_attrs: dict[str, Any] | None = None
        if instrumentor.is_enabled():
            span_attrs = {
                "http.request.method": method,
                "url.full": target,
                "url.path": path,
            }
            if params:
                span_attrs["url.query"] = str(params)

        # Prepare request kwargs
        request_kwargs: dict[str, Any] = {
            "method": method,
            "target": target,
        }

        if request_headers:
            request_kwargs["headers"] = request_headers
        if body is not None:
            request_kwargs["body"] = body
        if self._request_timeout is not None:
            request_kwargs["request_timeout"] = self._request_timeout

        with span_context(f"kibana.{method.lower()}", attributes=span_attrs) as span:
            # Perform the request (translating transport-layer errors to kibana.exceptions)
            with translate_transport_errors():
                response: TransportApiResponse = self._transport.perform_request(
                    **request_kwargs
                )

            # Add response status to span
            if span is not None:
                span.set_attribute(
                    "http.response.status_code",
                    response.meta.status,
                )

            # Wrap the raw transport response in a typed ApiResponse and
            # check for errors
            return self._process_response(wrap_api_response(response))  # type: ignore[return-value]

    def _process_response(self, response: ApiResponse[Any]) -> ApiResponse[Any]:
        """
        Process API response and raise exceptions for error status codes.

        :param response: API response from transport
        :return: The response if successful
        :raises ApiError: If the response indicates an error
        """
        status = response.meta.status

        # Check if this is an error response
        if status >= 400:
            # Extract error message from response body
            error_message = self._extract_error_message(response.body)

            # Log error
            logger.debug(
                "Request failed with status %s: %s",
                status,
                error_message,
            )

            # Get the appropriate exception class for this status code
            exception_class = HTTP_EXCEPTIONS.get(status, ApiError)

            # Raise the exception
            raise exception_class(
                message=error_message,
                meta=response.meta,
                body=response.body,
            )

        # Log successful response at DEBUG level
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(
                "Request completed successfully with status %s",
                status,
            )
            # Redacted and truncated for debugging -- redaction runs on the
            # object first, so truncation can never emit an unscrubbed prefix.
            logger.debug(
                "Response body: %s", _format_response_body_for_log(response.body)
            )

        return response

    def _extract_error_message(self, body: Any) -> str:
        """
        Extract error message from response body.

        :param body: Response body
        :return: Error message string
        """
        return extract_error_message(body)
