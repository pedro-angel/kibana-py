"""The guarded OpenTelemetry imports, loaded the first time telemetry is used.

Importing this module imports the OpenTelemetry SDK and its OTLP exporters, gRPC
included. Nothing in the package imports it at module level: read these names from
:mod:`kibana.observability._imports`, which loads this module on first access.
"""

from __future__ import annotations

from kibana.observability._imports import _report_guarded_import_failure

# ---------- Trace SDK availability ----------
# Every guard in this module catches ``Exception``, not ``ImportError`` alone.
# A *missing* distribution raises ImportError, but a *corrupted or
# version-mismatched* one raises whatever its module body raises while
# executing: AttributeError against a dependency that no longer exports a
# symbol, or -- the failure people actually hit in the wild -- TypeError out
# of generated protobuf code when protobuf and the exporter disagree about
# descriptor formats. Guessing the exception type is how a guard silently
# stops guarding, so the type is not guessed. These try blocks contain
# nothing but import statements, so the only thing the broad except can
# swallow is a broken third-party install, and the whole point of the guards
# is that such an install degrades observability instead of raising out of
# whatever call first used telemetry (#76). Which failure
# happened is not swallowed: `_report_guarded_import_failure` tells the two
# apart and warns (rather than whispers "install it") when the package is
# present but broken.
try:
    from opentelemetry import trace  # noqa: F401
    from opentelemetry.sdk.resources import (  # noqa: F401
        SERVICE_NAME,
        SERVICE_VERSION,
        Resource,
    )
    from opentelemetry.sdk.trace import TracerProvider  # noqa: F401
    from opentelemetry.sdk.trace.export import (  # noqa: F401
        BatchSpanProcessor,
        ConsoleSpanExporter,
    )
    from opentelemetry.semconv.resource import ResourceAttributes  # noqa: F401
    from opentelemetry.trace import Span, Status, StatusCode, Tracer  # noqa: F401

    # The gRPC and HTTP OTLP trace exporters ship as separate, independently
    # optional distributions (opentelemetry-exporter-otlp-proto-grpc /
    # -http). Each is imported in its own nested try so that either one
    # being absent degrades only that exporter, not the whole SDK (#68).
    try:
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (  # noqa: F401
            OTLPSpanExporter,
        )

        GRPC_EXPORTER_AVAILABLE = True
    except Exception as e:
        _report_guarded_import_failure(
            "gRPC OTLP trace exporter",
            e,
            "pip install opentelemetry-exporter-otlp-proto-grpc",
        )
        OTLPSpanExporter = None  # type: ignore[misc, assignment]
        GRPC_EXPORTER_AVAILABLE = False

    try:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (  # noqa: F401
            OTLPSpanExporter as HTTPOTLPSpanExporter,
        )

        HTTP_EXPORTER_AVAILABLE = True
    except Exception as e:
        _report_guarded_import_failure(
            "HTTP OTLP trace exporter",
            e,
            "pip install opentelemetry-exporter-otlp-proto-http",
        )
        HTTPOTLPSpanExporter = None  # type: ignore[misc, assignment]
        HTTP_EXPORTER_AVAILABLE = False

    OTEL_AVAILABLE = True
except Exception as e:
    OTEL_AVAILABLE = False
    GRPC_EXPORTER_AVAILABLE = False
    HTTP_EXPORTER_AVAILABLE = False
    OTLPSpanExporter = None  # type: ignore[misc, assignment]
    HTTPOTLPSpanExporter = None  # type: ignore[misc, assignment]
    SERVICE_NAME = None  # type: ignore[misc, assignment]
    SERVICE_VERSION = None  # type: ignore[misc, assignment]
    Resource = None  # type: ignore[misc, assignment]
    ResourceAttributes = None  # type: ignore[misc, assignment]
    Span = None  # type: ignore[misc, assignment]
    Status = None  # type: ignore[misc, assignment]
    StatusCode = None  # type: ignore[misc, assignment]
    Tracer = None  # type: ignore[misc, assignment]
    TracerProvider = None  # type: ignore[misc, assignment]
    BatchSpanProcessor = None  # type: ignore[misc, assignment]
    ConsoleSpanExporter = None  # type: ignore[misc, assignment]
    trace = None  # type: ignore[misc, assignment]
    _report_guarded_import_failure(
        "OpenTelemetry tracing SDK",
        e,
        "pip install kibana-py[observability]",
    )

# ---------- Log SDK availability ----------
try:
    # OpenTelemetry 1.46 made the logs API public (`opentelemetry.logs`,
    # `opentelemetry.sdk.logs`) and deprecated the `_logs` modules; older
    # releases (>=1.39, the supported floor) only have `_logs`. Prefer the public
    # names and fall back, so neither range warns or breaks. ConsoleLogRecordExporter
    # replaced ConsoleLogExporter in 1.39 and is the only name 1.46 still has.
    try:
        from opentelemetry.logs import (  # noqa: F401
            LogRecord,
            SeverityNumber,
            get_logger_provider,
            set_logger_provider,
        )
        from opentelemetry.sdk.logs import LoggerProvider  # noqa: F401
        from opentelemetry.sdk.logs.export import (  # noqa: F401
            BatchLogRecordProcessor,
            ConsoleLogRecordExporter,
        )
    except ModuleNotFoundError:
        from opentelemetry._logs import (  # type: ignore[no-redef] # noqa: F401
            LogRecord,
            SeverityNumber,
            get_logger_provider,
            set_logger_provider,
        )
        from opentelemetry.sdk._logs import (  # type: ignore[no-redef] # noqa: F401
            LoggerProvider,
        )
        from opentelemetry.sdk._logs.export import (  # type: ignore[no-redef] # noqa: F401
            BatchLogRecordProcessor,
            ConsoleLogRecordExporter,
        )

    try:
        # Public module since OpenTelemetry 1.46 (the `_log_exporter` one is
        # deprecated there); older releases only have `_log_exporter`.
        try:
            from opentelemetry.exporter.otlp.proto.grpc.log_exporter import (  # noqa: F401
                OTLPLogExporter,
            )
        except ModuleNotFoundError:
            from opentelemetry.exporter.otlp.proto.grpc._log_exporter import (  # type: ignore[no-redef] # noqa: F401
                OTLPLogExporter,
            )

        GRPC_LOG_EXPORTER_AVAILABLE = True
    except Exception as e:
        _report_guarded_import_failure(
            "gRPC OTLP log exporter",
            e,
            "pip install opentelemetry-exporter-otlp-proto-grpc",
        )
        OTLPLogExporter = None  # type: ignore[misc, assignment]
        GRPC_LOG_EXPORTER_AVAILABLE = False

    try:
        try:
            from opentelemetry.exporter.otlp.proto.http.log_exporter import (  # noqa: F401
                OTLPLogExporter as HTTPOTLPLogExporter,
            )
        except ModuleNotFoundError:
            from opentelemetry.exporter.otlp.proto.http._log_exporter import (  # type: ignore[no-redef] # noqa: F401
                OTLPLogExporter as HTTPOTLPLogExporter,
            )

        HTTP_LOG_EXPORTER_AVAILABLE = True
    except Exception as e:
        _report_guarded_import_failure(
            "HTTP OTLP log exporter",
            e,
            "pip install opentelemetry-exporter-otlp-proto-http",
        )
        HTTPOTLPLogExporter = None  # type: ignore[misc, assignment]
        HTTP_LOG_EXPORTER_AVAILABLE = False

    OTEL_LOGS_AVAILABLE = True
except Exception as e:
    OTEL_LOGS_AVAILABLE = False
    GRPC_LOG_EXPORTER_AVAILABLE = False
    HTTP_LOG_EXPORTER_AVAILABLE = False
    SeverityNumber = None  # type: ignore[misc, assignment]
    LogRecord = None  # type: ignore[misc, assignment]
    get_logger_provider = None  # type: ignore[misc, assignment]
    set_logger_provider = None  # type: ignore[misc, assignment]
    BatchLogRecordProcessor = None  # type: ignore[misc, assignment]
    # Bound here for the same reason as every other name in this branch:
    # `_logging.py`'s `_setup_log_forwarding` imports ConsoleLogRecordExporter
    # from this module, so leaving it unbound turns a missing logs SDK into an
    # ImportError at *call* time -- the same unbound-name defect as #68/#70,
    # just deferred by one import (#76).
    ConsoleLogRecordExporter = None  # type: ignore[misc, assignment]
    LoggerProvider = None  # type: ignore[misc, assignment]
    OTLPLogExporter = None  # type: ignore[misc, assignment]
    HTTPOTLPLogExporter = None  # type: ignore[misc, assignment]
    # NOTE: do not rebind OTLPSpanExporter / HTTPOTLPSpanExporter here — they
    # belong to the trace try/except above and may already be correctly
    # bound (real exporter or None) by the time this block runs. Clobbering
    # them unconditionally silently disabled working trace exporters (#70).
    _report_guarded_import_failure(
        "OpenTelemetry logs SDK",
        e,
        "pip install opentelemetry-exporter-otlp-proto-grpc "
        "opentelemetry-exporter-otlp-proto-http",
    )
