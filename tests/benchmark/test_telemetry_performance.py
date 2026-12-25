"""Performance validation tests for telemetry functionality."""

import statistics
import time

import pytest

# Check if OpenTelemetry is available
try:
    import importlib.util

    OTEL_AVAILABLE = importlib.util.find_spec("opentelemetry") is not None
except ImportError:
    OTEL_AVAILABLE = False

from utils import create_test_kibana_client, is_kibana_available

# Skip all tests if Kibana is not available
pytestmark = [
    pytest.mark.skipif(
        not is_kibana_available(),
        reason="Kibana not available. Set KIBANA_URL or start elastic-start-local stack.",
    ),
    pytest.mark.benchmark,
]


@pytest.fixture
def performance_test_config():
    """Configuration for performance tests."""
    return {
        "num_iterations": 10,
        "warmup_iterations": 2,
        "max_overhead_ratio": 1.5,  # 50% overhead maximum
        "max_absolute_overhead_ms": 100,  # 100ms absolute maximum
    }


@pytest.mark.skipif(
    not OTEL_AVAILABLE,
    reason="OpenTelemetry not installed. Install with: pip install kibana-py[observability]",
)
class TestTelemetryOverhead:
    """Test telemetry performance overhead."""

    def test_telemetry_enabled_vs_disabled_overhead(self, performance_test_config):
        """Test performance overhead when telemetry is enabled vs disabled.

        Each request takes about 20 ms, so a few slow requests can move a
        mean of 10 far enough to fail the ratio check with no regression (the
        0.8.0 gate saw 1.86x, then a pass on rerun). The test therefore takes
        five times as many samples and compares medians, which a few outliers
        cannot move. The limits it checks are unchanged.
        """
        from kibana.observability import KibanaInstrumentor, configure_opentelemetry

        num_iterations = performance_test_config["num_iterations"] * 5
        warmup_iterations = performance_test_config["warmup_iterations"]

        instrumentor = KibanaInstrumentor.get_instance()
        instrumentor.disable()
        configure_opentelemetry(
            enabled=True,
            service_name="performance-test",
            exporter="otlp",
            endpoint="http://localhost:8200",
        )
        assert instrumentor.is_enabled(), (
            "Telemetry did not turn on: this test needs the APM server of the local "
            "stack at http://localhost:8200"
        )
        provider = instrumentor._tracer_provider

        disabled_times: list[float] = []
        enabled_times: list[float] = []
        client = create_test_kibana_client()

        # One sample of each per round, on one client, swapping which goes first, so
        # that a change in the host's load reaches both sides alike (see
        # test_zero_overhead_when_disabled). The switch is outside the timed part.
        pair = [(False, disabled_times), (True, enabled_times)]
        try:
            for iteration in range(warmup_iterations + num_iterations):
                for enabled, times in pair:
                    if enabled:
                        instrumentor.enable(tracer_provider=provider)
                    else:
                        instrumentor.disable()
                    assert instrumentor.is_enabled() is enabled
                    start_time = time.perf_counter()
                    client.status.get_status()
                    elapsed = time.perf_counter() - start_time
                    if iteration >= warmup_iterations:
                        times.append(elapsed)
                pair.reverse()
        finally:
            client.close()
            instrumentor.disable()

        # Calculate statistics
        disabled_median = statistics.median(disabled_times)
        enabled_median = statistics.median(enabled_times)
        overhead_ratio = enabled_median / disabled_median if disabled_median > 0 else 1
        absolute_overhead = (enabled_median - disabled_median) * 1000  # Convert to ms

        print(
            f"Disabled median: {disabled_median*1000:.2f}ms (n={len(disabled_times)})"
        )
        print(f"Enabled median: {enabled_median*1000:.2f}ms (n={len(enabled_times)})")
        print(f"Overhead ratio: {overhead_ratio:.2f}x")
        print(f"Absolute overhead: {absolute_overhead:.2f}ms")

        # Validate overhead is acceptable
        assert (
            overhead_ratio <= performance_test_config["max_overhead_ratio"]
        ), f"Telemetry overhead too high: {overhead_ratio:.2f}x (max: {performance_test_config['max_overhead_ratio']}x)"

        assert (
            absolute_overhead <= performance_test_config["max_absolute_overhead_ms"]
        ), f"Absolute overhead too high: {absolute_overhead:.2f}ms (max: {performance_test_config['max_absolute_overhead_ms']}ms)"

    def test_zero_overhead_when_disabled(self, performance_test_config):
        """Test that there's truly zero overhead when telemetry is disabled."""
        from kibana.observability import KibanaInstrumentor

        # Ensure telemetry is disabled
        instrumentor = KibanaInstrumentor.get_instance()
        instrumentor.disable()

        num_iterations = performance_test_config["num_iterations"] * 5
        warmup_iterations = performance_test_config["warmup_iterations"]

        baseline_times: list[float] = []
        disabled_times: list[float] = []
        client = create_test_kibana_client()

        def baseline() -> None:
            # Direct API call without any telemetry involvement
            response = client.perform_request("GET", "/api/status")
            assert response.meta.status == 200

        def disabled() -> None:
            # The high-level API that could have telemetry
            client.status.get_status()

        # One sample of each per round, on one client, swapping which goes first.
        # Measuring all of one and then all of the other let a change in the
        # host's load between the two blocks read as overhead (one gate run saw
        # 1.32x); alternating puts both samples under the same load.
        pair = [(baseline, baseline_times), (disabled, disabled_times)]
        try:
            for _ in range(warmup_iterations):
                baseline()
                disabled()

            for _ in range(num_iterations):
                for call, times in pair:
                    start_time = time.perf_counter()
                    call()
                    times.append(time.perf_counter() - start_time)
                pair.reverse()
        finally:
            client.close()

        # MEDIAN, not mean, and an absolute floor before the ratio is allowed to
        # fail the test. Both samples are dominated by the same network round trip
        # (~13ms here), while the thing under test -- client-side cost when
        # telemetry is off -- is microseconds. A ratio of two means over 50 samples
        # is therefore a measure of network jitter, not of overhead: observed
        # readings on an idle host ranged 0.97x, 1.04x, 1.59x for identical code,
        # and a ratio BELOW 1.0 is physically impossible as overhead. A single
        # outlier moves a mean and barely moves a median.
        #
        # The floor is what makes this honest: with a sub-millisecond true
        # difference, no ratio computed from millisecond-scale samples means
        # anything. Real overhead -- an accidental extra request, a synchronous
        # export -- costs milliseconds and still fails both conditions.
        baseline_median = statistics.median(baseline_times)
        disabled_median = statistics.median(disabled_times)
        overhead_ratio = disabled_median / baseline_median if baseline_median > 0 else 1
        absolute_overhead_ms = (disabled_median - baseline_median) * 1000

        print(f"Baseline median: {baseline_median*1000:.2f}ms")
        print(f"Disabled median: {disabled_median*1000:.2f}ms")
        print(f"Overhead ratio: {overhead_ratio:.2f}x")
        print(f"Absolute overhead: {absolute_overhead_ms:.2f}ms")

        # Fails only when the overhead is BOTH proportionally large and large
        # enough in absolute terms to be a real cost rather than jitter.
        assert overhead_ratio <= 1.1 or absolute_overhead_ms <= 2.0, (
            f"Unexpected overhead when disabled: {overhead_ratio:.2f}x "
            f"({absolute_overhead_ms:.2f}ms over a "
            f"{baseline_median*1000:.2f}ms baseline)"
        )


class TestMemoryUsage:
    """Test memory usage of telemetry functionality."""

    def test_memory_usage_when_disabled(self):
        """Test that memory usage is minimal when telemetry is disabled."""
        import gc

        import psutil

        from kibana.observability import KibanaInstrumentor

        # Ensure telemetry is disabled
        instrumentor = KibanaInstrumentor.get_instance()
        instrumentor.disable()

        # Force garbage collection
        gc.collect()

        # Measure baseline memory
        process = psutil.Process()
        baseline_memory = process.memory_info().rss

        # Create and use client without telemetry
        client = create_test_kibana_client()
        try:
            for _ in range(10):
                client.status.get_status()
        finally:
            client.close()

        # Force garbage collection
        gc.collect()

        # Measure memory after operations
        final_memory = process.memory_info().rss
        memory_increase = final_memory - baseline_memory

        print(f"Memory increase: {memory_increase / 1024 / 1024:.2f} MB")

        # 10 API calls with telemetry disabled should use very little memory
        assert (
            memory_increase < 5 * 1024 * 1024
        ), f"Excessive memory usage with telemetry disabled: {memory_increase / 1024 / 1024:.2f} MB"

    @pytest.mark.skipif(
        not OTEL_AVAILABLE,
        reason="OpenTelemetry not installed. Install with: pip install kibana-py[observability]",
    )
    def test_memory_usage_when_enabled(self):
        """Test memory usage when telemetry is enabled."""
        import gc

        import psutil

        from kibana.observability import KibanaInstrumentor, configure_opentelemetry

        # Configure telemetry
        configure_opentelemetry(
            enabled=True, service_name="memory-test", exporter="console"
        )

        # Force garbage collection
        gc.collect()

        # Measure baseline memory
        process = psutil.Process()
        baseline_memory = process.memory_info().rss

        # Create and use client with telemetry
        client = create_test_kibana_client()
        try:
            for _ in range(10):
                client.status.get_status()
        finally:
            client.close()

        # Force garbage collection
        gc.collect()

        # Measure memory after operations
        final_memory = process.memory_info().rss
        memory_increase = final_memory - baseline_memory

        print(f"Memory increase with telemetry: {memory_increase / 1024 / 1024:.2f} MB")

        # 10 API calls with telemetry enabled should use at most 10MB
        assert (
            memory_increase < 10 * 1024 * 1024
        ), f"Excessive memory usage with telemetry: {memory_increase / 1024 / 1024:.2f} MB"

        # Cleanup
        instrumentor = KibanaInstrumentor.get_instance()
        instrumentor.disable()
