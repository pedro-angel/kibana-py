# Architecture

This document provides an overview of the kibana-py architecture, design patterns, and key architectural decisions.

## System Context

```{mermaid}
flowchart LR
    app["Your application"] --> client["kibana-py<br/>Kibana / AsyncKibana"]
    client -- "HTTP(S) via elastic-transport" --> kibana["Kibana REST API"]
    kibana --> es[("Elasticsearch")]
    client -. "optional OTLP traces & logs" .-> otel["OpenTelemetry collector / APM"]
```

kibana-py is a client library: it holds no state of its own beyond per-client caches, and
every operation is an HTTP request to the Kibana REST API (which in turn talks to
Elasticsearch). Observability export is optional and off by default.

## Project Structure

```
kibana/                      # Main package
├── __init__.py             # Public API exports
├── _version.py             # Version string
├── exceptions.py           # Exception hierarchy
├── serializer.py           # JSON serialization
├── observability/          # OpenTelemetry integration (package)
├── _utils.py               # Internal utilities
├── _sync/                  # Synchronous client implementation
│   ├── __init__.py
│   └── client/
│       ├── __init__.py     # Kibana client exports
│       ├── _base.py        # BaseClient implementation
│       ├── connectors.py   # ConnectorsClient
│       ├── spaces.py       # SpacesClient
│       ├── saved_objects.py # SavedObjectsClient
│       ├── status.py       # StatusClient
│       └── utils.py        # NamespaceClient and utilities
└── _async/                 # Asynchronous client implementation
    ├── __init__.py
    └── client/
        ├── __init__.py
        ├── _base.py        # AsyncBaseClient
        ├── connectors.py   # AsyncConnectorsClient
        ├── spaces.py       # AsyncSpacesClient
        ├── saved_objects.py # AsyncSavedObjectsClient
        ├── status.py       # AsyncStatusClient
        └── utils.py        # AsyncNamespaceClient
```

## Core Architectural Principles

### 1. Consistency Over Convenience

All API clients follow identical patterns for similar operations:
- Space support works the same way across all clients
- Error handling is consistent
- Parameter naming follows conventions
- Response handling is uniform

### 2. Extensibility by Design

The architecture supports the full Kibana REST API:
- Base classes provide common functionality
- New clients can be added without architectural changes
- Composition and inheritance patterns scale to dozens of clients
- Plugin-specific APIs follow the same patterns

### 3. Developer Experience First

- Pythonic interfaces over direct API mapping
- Automatic configuration detection
- Clear error messages with actionable guidance
- Consistent parameter naming and behavior

### 4. Performance and Efficiency

- Unused features add no per-request work (telemetry off creates no spans), and
  OpenTelemetry is imported only when telemetry is first used
- Namespace clients are small wrappers that share the parent client's connections
- Efficient caching with configurable TTL
- Minimal API calls through intelligent validation

## Client Hierarchy

### Base Client Architecture

The relationships are composition-first: only `Kibana`/`AsyncKibana` inherit from
`BaseClient`. Namespace clients do **not** inherit from it — they wrap the parent client
and delegate requests to it.

```{mermaid}
classDiagram
    class BaseClient {
        transport, auth, serialization
        perform_request()
        options()
    }
    class Kibana {
        namespace clients as attributes
        space(space_id)
    }
    class NamespaceClient {
        _client
        _build_space_path()
        perform_request()
    }
    class ConnectorsClient
    class SpacesClient
    class SpaceScopedKibana {
        same API surface, space-scoped
    }
    BaseClient <|-- Kibana : inherits
    Kibana "1" *-- "many" NamespaceClient : instantiates in __init__
    NamespaceClient <|-- ConnectorsClient
    NamespaceClient <|-- SpacesClient
    NamespaceClient ..> BaseClient : delegates requests via _client
    SpaceScopedKibana ..> Kibana : wraps with space context
```

| Edge | Meaning |
|------|---------|
| `Kibana` → `BaseClient` | Inheritance — `class Kibana(BaseClient)` owns transport, auth, serialization. |
| `Kibana` → namespace clients | Composition — all of them are instantiated eagerly in `Kibana.__init__` (`self.connectors = ConnectorsClient(self)`, …). |
| namespace client → `BaseClient` | Delegation — `NamespaceClient` holds `_client` and forwards `perform_request` to it; it does **not** subclass `BaseClient`. |
| `SpaceScopedKibana` → `Kibana` | Wrapper — the same API surface with every operation scoped to one space. |

### BaseClient

The `BaseClient` provides core functionality:

```python
class BaseClient:
    """Base client with transport and authentication."""

    def __init__(
        self,
        hosts: str | list[str] | None = None,
        *,
        api_key: str | tuple[str, str] | None = None,
        basic_auth: tuple[str, str] | None = None,
        bearer_auth: str | None = None,
        _transport: Transport | None = None,
    ):
        # Initialize transport
        # Set up authentication
        # Configure serialization
```

**Responsibilities**:
- Transport initialization and management
- Authentication header resolution
- Request execution via elastic-transport
- Response processing and error handling
- Options pattern for per-request configuration

### NamespaceClient

The `NamespaceClient` wraps a parent `BaseClient` and adds space support (it delegates
requests to the parent rather than inheriting from it):

```python
class NamespaceClient:
    """Base class for all namespace clients."""

    def __init__(
        self,
        client: BaseClient,
        default_space_id: str | None = None,
        validate_spaces: bool = True,
    ) -> None:
        self._client = client  # delegate requests to the parent client
        self._default_space_id = default_space_id
        self._validate_spaces = validate_spaces

    @property
    def _space_validation_cache(self) -> SpaceValidationCache:
        """The parent client's space cache -- borrowed, never owned.

        Resolved per use, so a namespace always follows its parent's current
        cache (5-minute TTL, one per Kibana/AsyncKibana instance).
        """
        return shared_space_cache(self._client)
```

**Responsibilities**:
- Space path construction (`/s/{space_id}/api/...`)
- Space ID format validation
- Space existence validation against the client-wide cache
- Cache management (5-minute TTL)
- Error enhancement with space context

### API Clients

Individual API clients inherit from `NamespaceClient`:

```python
class ConnectorsClient(NamespaceClient):
    """Client for the Kibana Connectors API."""

    def create(self, *, name: str, ..., space_id: str | None = None):
        path = self._build_space_path("/api/actions/connector", space_id)
        return self.perform_request(method="POST", path=path, body=...)
```

**Responsibilities**:
- API-specific method implementations
- Request body construction
- Response parsing
- API-specific error handling

## Key Design Patterns

### 1. Space Support Pattern

All clients that support spaces use the same pattern. A space-scoped call flows like
this (validation is cached, so the `spaces.get` round-trip happens at most once per
space per TTL window):

```{mermaid}
sequenceDiagram
    participant App as Caller
    participant NS as ConnectorsClient
    participant Base as Kibana (BaseClient)
    participant Srv as Kibana server
    App->>NS: create(name=..., space_id="marketing")
    NS->>NS: _build_space_path(): validate id format
    opt space validation on, cache miss
        NS->>Base: spaces.get(id="marketing")
        Base->>Srv: GET /api/spaces/space/marketing
        Srv-->>Base: 200 OK
        NS->>NS: cache existence (TTL 5 min)
    end
    NS->>Base: perform_request(POST /s/marketing/api/actions/connector)
    Base->>Srv: HTTP POST with auth headers + serialized body
    Srv-->>Base: 200 + JSON
    Base-->>App: ObjectApiResponse
```

In code:

```python
def method(
    self,
    *,
    param: str,
    space_id: str | None = None,
    validate_space: bool | None = None,
) -> ObjectApiResponse[dict[str, Any]]:
    """Method with space support."""
    # Override validation if specified
    original_validate = self._validate_spaces
    if validate_space is not None:
        self._validate_spaces = validate_space

    try:
        # Build space-aware path
        path = self._build_space_path("/api/endpoint", space_id)

        # Make request
        return self.perform_request(method="POST", path=path, body=...)
    finally:
        # Restore original setting
        self._validate_spaces = original_validate
```

**Benefits**:
- Consistent API across all clients
- Automatic space validation
- Per-operation validation override
- Efficient caching

### 2. Authentication Resolution

Authentication is resolved in order of precedence:

1. API key (string or tuple format)
2. Basic auth (username/password tuple)
3. Bearer token (string)

```python
def resolve_auth_headers(
    api_key: str | tuple[str, str] | None = None,
    basic_auth: tuple[str, str] | None = None,
    bearer_auth: str | None = None,
) -> dict[str, str]:
    """Resolve authentication to HTTP headers."""
    if api_key:
        # Handle API key
    elif basic_auth:
        # Handle basic auth
    elif bearer_auth:
        # Handle bearer token
    return headers
```

### 3. Error Handling

Custom exception hierarchy rooted at `KibanaException`:

```python
class KibanaException(Exception):
    """Base exception for all Kibana errors."""

class ApiError(KibanaException):
    """Base class for API errors."""

    def __init__(self, message: str, meta: ApiResponseMeta, body: Any):
        self.message = message
        self.meta = meta
        self.body = body

class NotFoundError(ApiError):
    """404 Not Found."""

class BadRequestError(ApiError):
    """400 Bad Request."""

class SpaceError(KibanaException):
    """Base class for space-related errors."""

class SpaceNotFoundError(SpaceError):
    """Space not found error."""

    def __init__(self, space_id: str):
        self.space_id = space_id
        super().__init__(f"Space not found: {space_id}")
```

HTTP status codes are mapped to specific exceptions; any other error status raises `ApiError`:

```python
HTTP_EXCEPTIONS = {
    400: BadRequestError,
    401: AuthenticationException,
    403: AuthorizationException,
    404: NotFoundError,
    409: ConflictError,
}
```

### 4. Serialization

Abstract `Serializer` base class with multiple implementations:

```python
class Serializer(ABC):
    """Abstract serializer interface."""

    @abstractmethod
    def dumps(self, data: Any) -> bytes:
        """Serialize data to bytes."""

    @abstractmethod
    def loads(self, data: bytes) -> Any:
        """Deserialize bytes to data."""

class JSONSerializer(Serializer):
    """Standard library JSON serializer."""

```

`JSONSerializer` (the standard-library `json` module) handles every JSON body.

### 5. Options Pattern

Per-request configuration via the `options()` method:

```python
# Override request timeout
response = client.options(request_timeout=30).connectors.get(id="connector-id")

# Add custom headers
response = client.options(headers={"X-Custom": "value"}).connectors.get(id="connector-id")

# Combine multiple options
response = client.options(
    request_timeout=30,
    headers={"X-Custom": "value"}
).connectors.get(id="connector-id")
```

## Sync/Async Architecture

### Dual Implementation

kibana-py provides both synchronous and asynchronous clients:

- **Sync**: `kibana._sync.client.*`
- **Async**: `kibana._async.client.*`

Both implementations follow the same patterns and provide identical APIs.

### Shared Components

Components shared between sync and async:
- Exception hierarchy (`exceptions.py`)
- Serialization (`serializer.py`)
- Observability (the `observability/` package)
- Utilities (`_utils.py`)

### Implementation Differences

Key differences between sync and async:

```python
# Sync
class BaseClient:
    def perform_request(self, method: str, path: str, **kwargs):
        return self._transport.perform_request(method, path, **kwargs)

# Async
class AsyncBaseClient:
    async def perform_request(self, method: str, path: str, **kwargs):
        return await self._transport.perform_request(method, path, **kwargs)
```

## Observability Integration

### OpenTelemetry Support

Built-in OpenTelemetry instrumentation:

```python
from kibana import configure_opentelemetry

configure_opentelemetry(
    enabled=True,
    service_name="my-app",
    exporter="otlp",
    endpoint="http://localhost:4317"
)
```

**Features**:
- Automatic span creation for API calls
- Trace context propagation
- Log-trace correlation
- Structured logging
- APM integration

### Instrumentation Points

- HTTP requests to Kibana API
- Space validation operations
- Cache hits/misses
- Error conditions

## Caching Strategy

### Space Validation Cache

Space validation results are cached to minimize API calls. The cache
(`kibana/_space_cache.py`) belongs to the top-level client, and every namespace
client borrows it — so a space is looked up once for the whole client, not once
per namespace:

```python
class SpaceValidationCache:
    def __init__(self) -> None:
        self.entries: dict[str, bool] = {}
        self.timestamps: dict[str, float] = {}
        self.ttl: float = DEFAULT_SPACE_CACHE_TTL  # 300.0 seconds
        self._lock = threading.Lock()
        self._generation = 0

    def lookup(self, space_id: str) -> bool | None:
        """The cached verdict, or None when absent or expired."""
        with self._lock:
            if space_id not in self.entries:
                return None
            stamp = self.timestamps.get(space_id, float("-inf"))
            if _now() - stamp >= self.ttl:  # _now is the time.monotonic seam
                self.entries.pop(space_id, None)  # evict, don't accumulate
                self.timestamps.pop(space_id, None)
                return None
            return self.entries[space_id]
```

**Cache Characteristics**:
- 5-minute TTL by default, measured on the monotonic clock (a wall-clock step
  cannot stretch or shrink a verdict)
- One cache per client instance, shared by every namespace client (not global),
  and by the clients `options()` returns (same server, same facts)
- Seeded by `client.space(...)`, whose construction-time check always asks the
  server (a scoped client must fail on a space that has since disappeared) and
  then stores the answer for its namespaces to reuse
- Automatic invalidation on TTL expiry
- Explicit invalidation: `spaces.create()` / `spaces.delete()` drop the affected
  space id, so a created space is usable immediately and a deleted one stops
  validating immediately
- Manual cache clearing available (`_clear_space_cache()` on any namespace
  client clears the shared cache)
- Thread-safe: every operation holds a `threading.Lock` (as
  `kibana/_rate_limiter.py` does). Writers snapshot a generation counter before
  asking the server and pass it to `remember()`, so an invalidation that lands
  while a lookup is in flight is never overwritten by the late verdict. No I/O
  happens under the lock, so two callers missing at once still both ask — the
  cost is a redundant request, never a wrong verdict

## Extension Points

### Adding New API Clients

To add a new API client:

1. **Inherit from NamespaceClient**:
   ```python
   class NewAPIClient(NamespaceClient):
       """Client for New API."""
   ```

2. **Implement methods**:
   ```python
   def create(self, *, name: str, space_id: str | None = None):
       path = self._build_space_path("/api/new-endpoint", space_id)
       return self.perform_request(method="POST", path=path, body=...)
   ```

3. **Add to main client**:
   ```python
   class Kibana(BaseClient):
       def _wire_namespaces(self) -> None:
           ...
           self.new_api = NewAPIClient(self)
   ```

   Do the same in `AsyncKibana`, and in the space-scoped clients when the API supports
   spaces.

See {doc}`adding-space-support` for detailed instructions.

### Custom Authentication

To add custom authentication:

1. **Extend resolve_auth_headers**:
   ```python
   def resolve_auth_headers(..., custom_auth: str | None = None):
       if custom_auth:
           return {"X-Custom-Auth": custom_auth}
       # ... existing logic
   ```

2. **Update BaseClient**:
   ```python
   class BaseClient:
       def __init__(self, ..., custom_auth: str | None = None):
           headers = resolve_auth_headers(..., custom_auth=custom_auth)
   ```

### Custom Serializers

To add a custom serializer:

```python
class CustomSerializer(Serializer):
    """Custom serializer implementation."""

    def dumps(self, data: Any) -> bytes:
        # Custom serialization logic
        pass

    def loads(self, data: bytes) -> Any:
        # Custom deserialization logic
        pass
```

## Design Decisions

### Why NamespaceClient?

**Decision**: Create a separate `NamespaceClient` base class for space support.

**Rationale**:
- Not all Kibana APIs support spaces
- Separates concerns (base functionality vs. space support)
- Allows clients to opt-in to space support
- Provides consistent space support across all clients

**Alternatives Considered**:
- Adding space support directly to `BaseClient` (rejected: not all APIs support spaces)
- Manual space path construction in each client (rejected: inconsistent, error-prone)

### Why Create Namespace Clients Eagerly?

**Decision**: Create every namespace client when the main client is created.

**Rationale**:
- They are plain attributes, so type checkers and editors see them without a property for each
- Creating one is cheap: it stores a reference to the parent client and opens no connection
- An `options()` clone gets its own set, bound to the clone

**Implementation**:
```python
def _wire_namespaces(self) -> None:
    self.connectors = ConnectorsClient(self)
    self.spaces = SpacesClient(self)
    # ... one line per namespace
```

### Why Keyword-Only Parameters?

**Decision**: Use keyword-only parameters for all client methods.

**Rationale**:
- Prevents positional argument errors
- Makes code more readable
- Allows adding new parameters without breaking changes
- Follows Python best practices

**Implementation**:
```python
def create(
    self,
    *,  # Force keyword-only
    name: str,
    config: dict[str, Any],
):
    pass
```

### Why Separate Sync/Async Implementations?

**Decision**: Maintain separate `_sync` and `_async` packages.

**Rationale**:
- Clear separation of concerns
- No async overhead for sync users
- Easier to maintain and test
- Follows patterns from other Python clients

**Alternatives Considered**:
- Single implementation with async/await everywhere (rejected: overhead for sync users)
- Wrapper approach (rejected: complexity, performance)

## Performance Considerations

### Space Validation Overhead

Space validation adds minimal overhead:
- First call: ~50-100ms (API call)
- Cached calls: <1ms (cache lookup)
- Cache hit ratio: >95% in typical usage

### Memory Usage

- Base client: ~1KB
- Each API client: ~500 bytes
- Space cache: ~100 bytes per space
- Total for typical usage: <10KB

### Network Efficiency

- Connection pooling via elastic-transport
- HTTP keep-alive enabled by default
- Configurable retry logic
- Request/response compression support

## Testing Architecture

### Unit Tests

- Mock transport layer
- Test client logic in isolation
- Fast execution (<10 seconds total)
- High coverage (>90%)

### Integration Tests

- Real Kibana instance
- Test actual API interactions
- Resource cleanup
- Graceful degradation

See {doc}`testing` for detailed testing guidelines.

## Future Considerations

### Planned Enhancements

- **Bulk Operations**: Consistent bulk operation support across clients
- **Async Improvements**: Enhanced async patterns and concurrency
- **Plugin APIs**: Support for plugin-specific APIs
- **Advanced Caching**: Configurable cache strategies

### Extensibility

The architecture is designed to support:
- 50+ API clients without changes
- Plugin-specific APIs
- Custom authentication methods
- Advanced caching strategies
- API versioning

## Additional Resources

- {doc}`adding-space-support` - Adding space support to new clients
- {doc}`testing` - Testing patterns and guidelines
- {doc}`contributing` - Contribution guidelines
- [Kibana API Documentation](https://www.elastic.co/guide/en/kibana/current/api.html)
- [elastic-transport Documentation](https://elastic-transport-python.readthedocs.io/)
