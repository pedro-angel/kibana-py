"""OpenTelemetry observability configuration for Kibana client.

This package was decomposed from a single ``observability.py`` module.
All public names are re-exported here so that existing imports
(``from kibana.observability import …``) continue to work unchanged.

Note that **mutable module state is deliberately not re-exported** — only
functions, classes and constants are. A re-exported list or flag is a
*snapshot* taken at import time: the defining module rebinding its own global
never updates the copy here, so readers of the copy and writers of the
original silently drift apart. That is exactly how the log-handler leak in
issue #76 happened (``_created_log_handlers``), so such state is now reached
through its defining module (``kibana.observability._logging``) only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

# Re-export configuration
from kibana.observability._config import (  # noqa: F401
    _parse_otlp_headers,
    configure_opentelemetry,
)

# Re-export exporter helpers
from kibana.observability._exporters import (  # noqa: F401
    _create_otlp_exporter,
    _create_otlp_exporter_with_error_handling,
    _create_otlp_log_exporter,
    _create_otlp_log_exporter_with_error_handling,
    _get_log_endpoint,
    _get_trace_endpoint,
)

# Re-export logging
from kibana.observability._logging import (  # noqa: F401
    OTelLogHandler,
    _cleanup_log_handlers,
    _setup_log_forwarding,
    get_log_forwarding_status,
    validate_log_forwarding_configuration,
    validate_log_forwarding_connectivity,
)

# Re-export tracing primitives
from kibana.observability._tracing import (  # noqa: F401
    KibanaInstrumentor,
    _get_kibana_py_version,
    _get_opentelemetry_logs_version,
    _get_opentelemetry_version,
    _get_python_version,
    _install_span_processors,
    create_span,
    safe_span_operation,
    set_span_error,
    span_context,
)

# Re-export validation helpers
from kibana.observability._validation import (  # noqa: F401
    _handle_telemetry_error,
    _mask_sensitive_info,
    _validate_apm_connectivity,
    validate_apm_server_availability,
)

if TYPE_CHECKING:
    from kibana.observability._imports import (  # noqa: F401
        GRPC_EXPORTER_AVAILABLE,
        GRPC_LOG_EXPORTER_AVAILABLE,
        HTTP_EXPORTER_AVAILABLE,
        HTTP_LOG_EXPORTER_AVAILABLE,
        OTEL_AVAILABLE,
        OTEL_LOGS_AVAILABLE,
        BatchLogRecordProcessor,
        LoggerProvider,
        SeverityNumber,
        set_logger_provider,
    )

# Availability flags and SDK classes, re-exported on first access: reading one loads
# the OpenTelemetry SDK and its exporters, which `import kibana` must not do.
_LAZY_EXPORTS = frozenset(
    {
        "GRPC_EXPORTER_AVAILABLE",
        "GRPC_LOG_EXPORTER_AVAILABLE",
        "HTTP_EXPORTER_AVAILABLE",
        "HTTP_LOG_EXPORTER_AVAILABLE",
        "OTEL_AVAILABLE",
        "OTEL_LOGS_AVAILABLE",
        "BatchLogRecordProcessor",
        "LoggerProvider",
        "SeverityNumber",
        "set_logger_provider",
    }
)


# Lists the lazy names too, so `from kibana.observability import *` still binds them
# (and therefore loads the SDK).
__all__ = [
    "GRPC_EXPORTER_AVAILABLE",
    "GRPC_LOG_EXPORTER_AVAILABLE",
    "HTTP_EXPORTER_AVAILABLE",
    "HTTP_LOG_EXPORTER_AVAILABLE",
    "OTEL_AVAILABLE",
    "OTEL_LOGS_AVAILABLE",
    "BatchLogRecordProcessor",
    "KibanaInstrumentor",
    "LoggerProvider",
    "OTelLogHandler",
    "SeverityNumber",
    "configure_opentelemetry",
    "create_span",
    "get_log_forwarding_status",
    "safe_span_operation",
    "set_logger_provider",
    "set_span_error",
    "span_context",
    "validate_apm_server_availability",
    "validate_log_forwarding_configuration",
    "validate_log_forwarding_connectivity",
]


def __getattr__(name: str) -> Any:
    """Resolve :data:`_LAZY_EXPORTS` on first access (PEP 562).

    The value is stored in the module, so later reads, which happen on every request
    while telemetry is on, are plain attribute lookups.
    """
    if name not in _LAZY_EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from kibana.observability import _sdk

    value = getattr(_sdk, name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | _LAZY_EXPORTS)
