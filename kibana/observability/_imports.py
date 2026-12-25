"""Shared constants, and OpenTelemetry names loaded on first use.

``OTEL_AVAILABLE``, ``trace``, ``TracerProvider`` and the other names of
:mod:`kibana.observability._sdk` can be read from this module, but importing the
OpenTelemetry SDK and its exporters (about 220 modules) took 28% of the time of
``import kibana`` where it was measured (315 ms with them, 226 ms without). So this
module imports them when one of those names is first read, which is when telemetry is
first used, and never for a client that leaves it off.

Submodules must therefore import these names **inside the function that uses them**: a
module-level ``from ._imports import TracerProvider`` loads the SDK at import time.
"""

from __future__ import annotations

import logging
import warnings
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from kibana.observability._sdk import *  # noqa: F403

# Set up logger
logger = logging.getLogger("kibana.observability")

# ---------- OTLP protocol constants ----------
# Single source of truth for which `protocol` strings this package treats as
# "HTTP-shaped" (requires an OTLP resource path like /v1/traces, defaults to
# port 4318) vs. the full set of protocol strings recognized at all. Defined
# here -- the one module the others already depend on, directly or
# transitively, with no risk of a circular import -- and reused (not
# re-hardcoded) by:
#   * _config.py     -- default-endpoint port bias, unrecognized-protocol
#                        warning check
#   * _exporters.py  -- _get_signal_endpoint's path-append decision, and the
#                        grpc/http branches in _create_otlp_exporter /
#                        _create_otlp_log_exporter
#   * _validation.py -- _validate_apm_connectivity's port guess
_HTTP_OTLP_PROTOCOLS = frozenset({"http/protobuf", "http"})
_SUPPORTED_OTLP_PROTOCOLS = frozenset({"grpc"}) | _HTTP_OTLP_PROTOCOLS

# The `exporter` values `configure_opentelemetry` knows how to build a span
# exporter from. Anything else produces no exporter at all, which is a
# configuration worth warning about rather than applying silently (#76).
_SUPPORTED_EXPORTERS = frozenset({"otlp", "console"})


def _report_guarded_import_failure(
    component: str, error: BaseException, install_hint: str
) -> None:
    """Report why an optional import failed, without misdiagnosing it.

    A missing distribution and a broken one need opposite advice, and the
    exception type is what tells them apart. ``ImportError`` means "not
    installed" — expected, opt-in, debug-level, and "install it" is the fix.
    Anything else means the package *is* installed and blew up while
    importing (a protobuf/grpc version conflict raising ``TypeError`` is the
    classic), which is a broken environment the user cannot fix by installing
    the package again — that deserves a warning, and one that says so.
    """
    if isinstance(error, ImportError):
        logger.debug(
            f"{component} not available ({error}). Install with: {install_hint}"
        )
        return

    message = (
        f"{component} is installed but failed to import "
        f"({type(error).__name__}: {error}). The features it provides are "
        "disabled. This is a corrupted or version-mismatched install — "
        "repair or align the versions of the OpenTelemetry packages and "
        "their dependencies; re-running the install command alone will not "
        "fix it."
    )
    logger.warning(message)
    # …and, best effort, again through `warnings`, because the log line alone
    # is not reliably visible: this package attaches a NullHandler to the
    # "kibana" logger, which suppresses logging's lastResort stderr fallback,
    # so an application that has not configured logging sees nothing at all.
    #
    # Best effort is not hedging. Under `-W error` (or a test suite's
    # `filterwarnings("error")`) `warnings.warn` RAISES, and this function
    # runs inside the very import guards whose whole job is to survive a
    # broken install: an exception here escapes the inner guard, gets caught
    # by the outer one, and makes kibana-py conclude the entire tracing SDK
    # failed over a fault in one optional exporter — before raising out of
    # the call that first used telemetry. A reporting channel must never be able to
    # turn a degraded install into a dead one, so if warning is fatal in this
    # process, the log line above is what remains.
    try:
        warnings.warn(message, RuntimeWarning, stacklevel=2)
    except Exception:  # pragma: no cover - depends on the process's -W flags
        pass


def __getattr__(name: str) -> Any:
    """Load the OpenTelemetry names on first access (PEP 562).

    The import system runs ``_sdk`` once, under its own lock, so concurrent first
    accesses are safe. Dunder names are refused before the import: tools probe modules
    for them, and a probe must not load the SDK. The value is stored in the module, so
    later reads are plain attribute lookups.
    """
    if name.startswith("__"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from kibana.observability import _sdk

    try:
        value = getattr(_sdk, name)
    except AttributeError:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None
    globals()[name] = value
    return value
