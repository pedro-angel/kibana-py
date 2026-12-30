# Observability Examples

Many examples include built-in OpenTelemetry support for distributed tracing and log forwarding.

## Overview

Learn how to:
- Configure OpenTelemetry tracing
- Enable log forwarding to APM
- Correlate logs with traces
- Monitor API operations

## Quick Start

```python
from kibana import Kibana
from examples.utils import configure_example_telemetry
import logging

# Configure telemetry
traces_enabled, logs_enabled = configure_example_telemetry(
    enabled=True,
    logs_enabled=True
)

# Create logger (the examples forward the "kibana" loggers by default)
logger = logging.getLogger("kibana.my-app")

# Initialize client
client = Kibana("http://localhost:5601")

# Operations are automatically traced
connector = client.connectors.create(
    name="My Connector",
    connector_type_id=".index",
    config={"index": "my-index"}
)

# Logs are automatically forwarded
logger.info(
    "Connector created",
    extra={
        "connector_id": connector.body["id"],
        "connector_type": ".index"
    }
)
```

## Configuration

### Environment Variables

```bash
# Trace configuration
export KIBANA_OTEL_ENABLED=true
export OTEL_SERVICE_NAME=my-app
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:8200

# Log forwarding
export KIBANA_OTEL_LOGS_ENABLED=true
export KIBANA_OTEL_LOGS_LEVEL=INFO  # the examples on this page log at INFO
export KIBANA_OTEL_LOGS_LOGGERS=kibana,my-app
```

### Programmatic Configuration

```python
from kibana import configure_opentelemetry

configure_opentelemetry(
    enabled=True,
    service_name="my-app",
    exporter="otlp",
    endpoint="http://localhost:8200"
)
```

## Structured Logging

```python
import logging

logger = logging.getLogger("kibana.my-app")

# Log with structured data
logger.info(
    "API request completed",
    extra={
        "http_method": "POST",
        "http_path": "/api/actions/connector",
        "http_status_code": 200,
        "response_time_ms": 150,
        "connector_id": "conn-123"
    }
)
```

## Log-Trace Correlation

When both traces and logs are enabled, a log record written inside a span carries the ids of
that span. The span of a request ends with the request, so open one around the request and
your own logs. `client` and `logger` are those of the quick start:

```python
from kibana.observability import span_context

# The request and the log share the trace of this span
with span_context("list-connectors"):
    response = client.connectors.get_all()
    logger.info(
        "Retrieved connectors",
        extra={
            "connector_count": len(response.body),
            "operation": "list_connectors"
        }
    )
```

In APM, you'll see:
- A trace with the `list-connectors` span and, under it, the span of `client.connectors.get_all()`
- The log message, with the `trace_id` and `span_id` of the `list-connectors` span
- Ability to navigate between traces and logs

## Viewing Telemetry Data

### In Kibana APM

1. Open Kibana: http://localhost:5601/app/apm
2. Select your service name
3. View traces and logs
4. Navigate between correlated data

### Example Trace

```
Service: my-app
Operation: POST /api/actions/connector
Duration: 150ms
Status: 200

Spans:
  ├─ HTTP POST /api/actions/connector (150ms)
  │  └─ Elasticsearch index operation (45ms)
  └─ Space validation (5ms)

Logs:
  [INFO] Connector created (connector_id=conn-123)
```

## Best Practices

1. **Use meaningful logger names** for filtering
2. **Include structured data** in log extra fields
3. **Set appropriate log levels** (WARNING for production)
4. **Monitor trace performance** for slow operations
5. **Use log forwarding** for error tracking

## With the Local Stack

With `elastic-start-local`:

```bash
./local-stack.sh -o start

# Telemetry is off by default; the APM token comes from elastic-start-local/.env
KIBANA_OTEL_ENABLED=true python examples/simple_index_connector.py
```

## Performance Considerations

### Log Level Filtering

```bash
# Production: Only forward important logs
export KIBANA_OTEL_LOGS_LEVEL=ERROR

# Development: Forward all logs
export KIBANA_OTEL_LOGS_LEVEL=DEBUG
```

### Logger Selection

```bash
# Forward specific loggers only
export KIBANA_OTEL_LOGS_LOGGERS=kibana,my-app,critical-module
```

### Cost When Disabled

```bash
export KIBANA_OTEL_ENABLED=false
export KIBANA_OTEL_LOGS_ENABLED=false
```

With telemetry disabled, a request creates no span and forwards no log record; the
tracing wrapper is a context manager that does nothing. Importing `kibana` does not import OpenTelemetry
either: the SDK and its OTLP exporters are loaded when telemetry is first used, so the
`observability` extra adds no import time to a process that leaves telemetry off.

## Troubleshooting

### Check Telemetry Status

The examples that support telemetry print its settings:

```
=== Telemetry Configuration ===
Traces Enabled: True
Service Name: my-app
OTLP Endpoint: http://localhost:8200
Protocol: grpc
Log Forwarding Enabled: True
Log Level: INFO
Log Loggers: kibana, my-app
Headers:
  authorization: Bearer you...oken
✅ Local .env file found: /path/to/kibana-py/elastic-start-local/.env
================================
```

These are the settings that the examples read, not a check that data arrives. Logs are
forwarded only when `Traces Enabled` is `True` too.

### Common Issues

1. **Traces not appearing**: Check `KIBANA_OTEL_ENABLED=true`
2. **Logs not appearing**: Check `KIBANA_OTEL_ENABLED=true` and `KIBANA_OTEL_LOGS_ENABLED=true`
3. **Authentication errors**: Verify APM token

## Next Steps

- [Observability User Guide](../user-guide/observability.md)
- [Telemetry Troubleshooting](../troubleshooting/telemetry.md)

## Related Documentation

- [Observability User Guide](../user-guide/observability.md)
- [Telemetry Troubleshooting](../troubleshooting/telemetry.md)
- [Log Forwarding Migration Guide](../migration-guides/log-forwarding.md)
