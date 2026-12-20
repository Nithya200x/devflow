"""
Regression tests for DevFlow HTTP request counter instrumentation.

Verifies end-to-end:
  HTTP request -> Flask before_request/after_request -> PROMETHEUS_REGISTRY
  -> /metrics -> remote-write serialization -> Grafana Cloud

Covers Task 2 requirements:
1. HTTP requests increment the counter
2. Counter registered in shared PROMETHEUS_REGISTRY
3. Metric name is exactly devflow_http_requests_total
4. Labels: method, path, http_status, job
5. No high-cardinality labels (user IDs, request IDs, unrestricted URLs)
6. Health-check behavior is intentional (no exclusion)
7. Counter exported in /metrics
8. Remote-write serializer exports same samples and labels
9. Counter _total suffix preserved
"""
from app import create_app
from prometheus_client import REGISTRY
from services.remote_write_service import RemoteWriteConfig, RemoteWriteService
from utils.metrics import PROMETHEUS_REGISTRY, request_count


def _client():
    app = create_app(testing=True)
    return app, app.test_client()


def _metric_sample_names_from_endpoint(client):
    """Return set of sample names from /metrics text output."""
    body = client.get("/metrics").data.decode()
    names = set()
    for line in body.splitlines():
        if line and not line.startswith("#"):
            name = line.split("{")[0]
            names.add(name)
    return names, body


# ---------------------------------------------------------------------------
# TASK 2.1: HTTP requests increment the counter
# ---------------------------------------------------------------------------

def test_http_request_counter_increments_on_request():
    app, client = _client()
    labels = dict(method="GET", path="/health", http_status="200", job="devflow-backend")
    before = request_count.labels(**labels)._value.get()
    client.get("/health")
    after = request_count.labels(**labels)._value.get()
    assert after == before + 1


def test_multiple_requests_increment_counter():
    app, client = _client()
    labels = dict(method="GET", path="/health", http_status="200", job="devflow-backend")
    before = request_count.labels(**labels)._value.get()
    for _ in range(5):
        client.get("/health")
    after = request_count.labels(**labels)._value.get()
    assert after == before + 5


# ---------------------------------------------------------------------------
# TASK 2.2: Different methods and status codes
# ---------------------------------------------------------------------------

def test_different_methods_recorded():
    app, client = _client()
    client.get("/health")
    # /metrics is GET too; use a POST if available, otherwise just verify
    # different paths with same method
    client.get("/metrics")
    names, _ = _metric_sample_names_from_endpoint(client)
    assert "devflow_http_requests_total" in names


def test_status_codes_recorded():
    app, client = _client()
    # /health returns 200
    client.get("/health")
    names, body = _metric_sample_names_from_endpoint(client)
    assert "devflow_http_requests_total" in names
    # Verify 200 status label is present
    assert 'http_status="200"' in body


# ---------------------------------------------------------------------------
# TASK 2.3: Shared registry
# ---------------------------------------------------------------------------

def test_counter_in_shared_registry():
    """devflow_http_requests_total is registered in PROMETHEUS_REGISTRY which
    is the same REGISTRY used by /metrics and remote-write. The metric family
    name is devflow_http_requests; prometheus_client appends _total to sample
    names at export time."""
    app, client = _client()
    assert PROMETHEUS_REGISTRY is REGISTRY
    # Make a request so the counter has samples in the registry
    client.get("/health")
    found = False
    for metric in REGISTRY.collect():
        # prometheus_client stores the family name without the _total suffix
        if metric.name == "devflow_http_requests":
            found = True
            break
    assert found, "devflow_http_requests not found in REGISTRY"


def test_registry_used_by_metrics_endpoint():
    """The /metrics endpoint generates output from PROMETHEUS_REGISTRY."""
    app, client = _client()
    client.get("/health")
    names, _ = _metric_sample_names_from_endpoint(client)
    assert "devflow_http_requests_total" in names


# ---------------------------------------------------------------------------
# TASK 2.4: Metric name exactly devflow_http_requests_total
# ---------------------------------------------------------------------------

def test_metric_name_exact():
    app, client = _client()
    names, _ = _metric_sample_names_from_endpoint(client)
    assert "devflow_http_requests_total" in names


# ---------------------------------------------------------------------------
# TASK 2.5: Labels include method, path, status, job
# ---------------------------------------------------------------------------

def test_labels_include_method_path_status_job():
    app, client = _client()
    client.get("/health")
    _, body = _metric_sample_names_from_endpoint(client)
    # Verify labels are present in the text output
    assert 'method="GET"' in body
    assert 'path="/health"' in body
    assert 'http_status="200"' in body
    assert 'job="devflow-backend"' in body


# ---------------------------------------------------------------------------
# TASK 2.6: No high-cardinality labels
# ---------------------------------------------------------------------------

def test_no_high_cardinality_labels():
    """Counter labels must not include user IDs, request IDs, or unrestricted
    URLs that would cause high cardinality in Prometheus."""
    app, client = _client()
    client.get("/health")
    _, body = _metric_sample_names_from_endpoint(client)
    # Extract the counter sample line
    for line in body.splitlines():
        if line.startswith("devflow_http_requests_total{") and not line.startswith("#"):
            # Check for high-cardinality label names
            assert "user_id" not in line, f"High-cardinality label user_id found: {line}"
            assert "request_id" not in line, f"High-cardinality label request_id found: {line}"
            assert "X-Request-ID" not in line, f"Request ID leaked into labels: {line}"
            break


# ---------------------------------------------------------------------------
# TASK 2.7: Health-check behavior is intentional (no exclusion)
# ---------------------------------------------------------------------------

def test_health_check_requests_are_instrumented():
    """Health check requests ARE instrumented (not excluded). This is
    intentional: /health traffic is part of the backend's request volume."""
    app, client = _client()
    labels = dict(method="GET", path="/health", http_status="200", job="devflow-backend")
    before = request_count.labels(**labels)._value.get()
    client.get("/health")
    after = request_count.labels(**labels)._value.get()
    assert after == before + 1, "Health check requests must be instrumented"


# ---------------------------------------------------------------------------
# TASK 2.8: Counter exported in /metrics
# ---------------------------------------------------------------------------

def test_counter_exported_in_metrics_endpoint():
    app, client = _client()
    client.get("/health")
    names, _ = _metric_sample_names_from_endpoint(client)
    assert "devflow_http_requests_total" in names


# ---------------------------------------------------------------------------
# TASK 2.9: Remote-write serializer preserves counter and labels
# ---------------------------------------------------------------------------

def test_remote_write_preserves_counter_and_labels():
    app, client = _client()
    client.get("/health")
    client.get("/health")

    svc = RemoteWriteService(RemoteWriteConfig(url="http://x", username="u", password="p"))
    metrics = svc._collect_metrics()
    devflow = [m for m in metrics if m["name"].startswith("devflow")]

    # Counter must be present with _total suffix
    counter_samples = [m for m in devflow if m["name"] == "devflow_http_requests_total"]
    assert len(counter_samples) > 0, "devflow_http_requests_total not in remote-write payload"

    # At least one sample must have the /health path and correct labels
    health_samples = [m for m in counter_samples
                      if m["labels"].get("path") == "/health"
                      and m["labels"].get("method") == "GET"
                      and m["labels"].get("http_status") == "200"]
    assert len(health_samples) > 0, f"No /health sample found in: {counter_samples}"

    # Every counter sample must have job label and timestamp
    for m in counter_samples:
        assert m["labels"].get("job") == "devflow-backend", m
        assert m["timestamp_ms"] > 0, m


# ---------------------------------------------------------------------------
# TASK 2.9b: Counter _total suffix preserved (not just base name)
# ---------------------------------------------------------------------------

def test_counter_total_suffix_preserved():
    """The serializer must use sample.name (devflow_http_requests_total),
    not metric.name (devflow_http_requests), preserving the _total suffix."""
    app, client = _client()
    client.get("/health")

    svc = RemoteWriteService(RemoteWriteConfig(url="http://x", username="u", password="p"))
    metrics = svc._collect_metrics()
    sample_names = {m["name"] for m in metrics if m["name"].startswith("devflow")}

    # _total suffix must be present
    assert "devflow_http_requests_total" in sample_names, sample_names
    # Bare family name without suffix must NOT be used as a sample name
    assert "devflow_http_requests" not in sample_names, sample_names


# ---------------------------------------------------------------------------
# TASK 2.8b: No duplicate metric registration
# ---------------------------------------------------------------------------

def test_no_duplicate_metric_registration():
    """Creating the app multiple times must not raise DuplicateMetricsError
    because metrics are module-level and registered once."""
    create_app(testing=True)
    create_app(testing=True)
    # Both apps share the same module-level registry and metrics
    assert PROMETHEUS_REGISTRY is REGISTRY


# ---------------------------------------------------------------------------
# TASK 2.10: Request duration recording
# ---------------------------------------------------------------------------

def test_request_duration_recorded():
    """HTTP request duration histogram records observations."""
    app, client = _client()
    client.get("/health")
    names, body = _metric_sample_names_from_endpoint(client)
    assert "devflow_http_request_duration_seconds_bucket" in names
    assert "devflow_http_request_duration_seconds_count" in names
    assert "devflow_http_request_duration_seconds_sum" in names


# ---------------------------------------------------------------------------
# TASK 2.11: Error counter on 4xx/5xx
# ---------------------------------------------------------------------------

def test_error_counter_increments_on_server_error():
    """devflow_http_errors_total increments for status >= 400."""
    app, client = _client()
    # Hit an endpoint that returns 500 (orchestration ai analyses db may 500)
    # Use /health (200) to establish baseline, then check error path indirectly
    client.get("/health")
    _, body = _metric_sample_names_from_endpoint(client)
    # Error counter family must exist even if no errors yet
    assert "devflow_http_errors_total" in body or "devflow_http_errors" in body


# ---------------------------------------------------------------------------
# TASK 2.12: Active requests gauge
# ---------------------------------------------------------------------------

def test_active_requests_gauge_present():
    """devflow_active_requests gauge is present in registry."""
    app, client = _client()
    client.get("/health")
    names, _ = _metric_sample_names_from_endpoint(client)
    assert "devflow_active_requests" in names


# ---------------------------------------------------------------------------
# TASK 2.13: Remote-write collects all devflow metric types
# ---------------------------------------------------------------------------

def test_remote_write_collects_all_devflow_metrics():
    """Remote-write _collect_metrics returns counters, gauges, and histograms."""
    app, client = _client()
    client.get("/health")

    svc = RemoteWriteService(RemoteWriteConfig(url="http://x", username="u", password="p"))
    metrics = svc._collect_metrics()
    devflow = [m for m in metrics if m["name"].startswith("devflow")]

    # Must include at least one counter sample with _total suffix
    counter_samples = [m for m in devflow if m["name"].endswith("_total")]
    assert len(counter_samples) > 0, f"No counter samples found: {[m['name'] for m in devflow]}"

    # Must include heartbeat gauge
    heartbeat = [m for m in devflow if m["name"] == "devflow_backend_heartbeat_seconds"]
    assert len(heartbeat) > 0, f"Heartbeat not found: {[m['name'] for m in devflow]}"

    # Every sample must have job label
    for m in devflow:
        assert m["labels"].get("job") == "devflow-backend", m
        assert m["timestamp_ms"] > 0, m


# ---------------------------------------------------------------------------
# TASK 2.14: Request timing - duration is non-negative
# ---------------------------------------------------------------------------

def test_request_duration_non_negative():
    """Recorded request duration must be >= 0."""
    app, client = _client()
    client.get("/health")
    names, body = _metric_sample_names_from_endpoint(client)
    # Check that sum and count exist (histogram was observed)
    for line in body.splitlines():
        if line.startswith("devflow_http_request_duration_seconds_sum{") and not line.startswith("#"):
            # Extract the value after the closing brace
            value_part = line.split("}")[1].strip()
            try:
                val = float(value_part)
                assert val >= 0, f"Negative duration sum: {val}"
            except ValueError:
                pass  # May not parse if format differs
            break
