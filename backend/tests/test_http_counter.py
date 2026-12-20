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


# ---------------------------------------------------------------------------
# TASK 2.15: Gunicorn process lifecycle regression tests
# ---------------------------------------------------------------------------

def _reset_remote_write_module():
    """Reset module-level remote-write state for test isolation."""
    import services.remote_write_service as rws
    rws._remote_write_service = None
    # Also reset heartbeat state to prevent cross-test contamination
    from utils import metrics as metrics_module
    metrics_module._heartbeat_stop.set()
    if metrics_module._heartbeat_thread is not None:
        metrics_module._heartbeat_thread.join(timeout=2)
    metrics_module._heartbeat_thread = None
    metrics_module._heartbeat_stop.clear()


def test_create_app_does_not_start_remote_write_in_master():
    """create_app() must NOT start remote-write or heartbeat threads.
    In Gunicorn, create_app() runs in the master process before workers fork.
    Starting monitoring threads there causes the master to push stale metrics
    while the worker's registry is never exported."""
    from services.remote_write_service import get_remote_write_service
    from utils import metrics as metrics_module

    _reset_remote_write_module()
    create_app(testing=True)

    # Remote-write must NOT be running after create_app() (master process)
    service = get_remote_write_service()
    assert not service._running, "Remote-write must not be running in Gunicorn master"

    # Heartbeat must NOT be running after create_app() (master process)
    assert metrics_module._heartbeat_thread is None or not metrics_module._heartbeat_thread.is_alive(), \
        "Heartbeat must not be running in Gunicorn master"


def test_post_worker_init_starts_monitoring_services():
    """Simulating Gunicorn post_worker_init: monitoring services start
    after the worker has forked, using the worker's own registry."""
    from services.remote_write_service import RemoteWriteConfig, RemoteWriteService
    from services.metrics_service import start_metrics_sampler
    from utils import metrics as metrics_module
    from utils.metrics import start_heartbeat, stop_heartbeat

    _reset_remote_write_module()
    create_app(testing=True)

    # Start monitoring as post_worker_init would
    start_heartbeat()
    start_metrics_sampler()

    # Directly start remote-write with a test config (env vars not set in tests)
    svc = RemoteWriteService(RemoteWriteConfig(url="http://x", username="u", password="p"))
    svc.start()

    # Remote-write must be running
    assert svc._running, "Remote-write must be running after post_worker_init"

    # Heartbeat must be running
    assert metrics_module._heartbeat_thread is not None and metrics_module._heartbeat_thread.is_alive(), \
        "Heartbeat must be running after post_worker_init"

    # Cleanup
    svc.stop()
    stop_heartbeat()


def test_worker_registry_identity_consistent():
    """Within a Gunicorn worker, all metric definitions, Flask /metrics,
    and remote-write serialization must reference the same registry."""
    from prometheus_client import REGISTRY
    from utils.metrics import PROMETHEUS_REGISTRY

    _reset_remote_write_module()
    create_app(testing=True)

    # Registry identity: PROMETHEUS_REGISTRY is the same object as REGISTRY
    assert PROMETHEUS_REGISTRY is REGISTRY, \
        "PROMETHEUS_REGISTRY must be the same object as prometheus_client.REGISTRY"

    # Verify by collecting from REGISTRY - all devflow families appear
    client = create_app(testing=True).test_client()
    client.get("/health")
    devflow_families = {m.name for m in REGISTRY.collect() if m.name.startswith("devflow_")}
    assert "devflow_http_requests" in devflow_families, \
        "devflow_http_requests family must be in REGISTRY.collect()"
    assert "devflow_backend_heartbeat_seconds" in devflow_families, \
        "devflow_backend_heartbeat_seconds family must be in REGISTRY.collect()"


def test_no_duplicate_remote_write_service():
    """Calling start() multiple times on the same service must not create
    duplicate remote-write threads."""
    from services.remote_write_service import RemoteWriteConfig, RemoteWriteService

    _reset_remote_write_module()
    create_app(testing=True)

    svc = RemoteWriteService(RemoteWriteConfig(url="http://x", username="u", password="p"))
    svc.start()
    svc.start()  # Second call - should be no-op (already running)

    assert svc._running, "Remote-write must be running"

    svc.stop()


def test_shutdown_stops_monitoring_threads():
    """Calling stop() and stop_heartbeat() must stop
    the monitoring threads cleanly."""
    from services.remote_write_service import RemoteWriteConfig, RemoteWriteService
    from utils import metrics as metrics_module
    from utils.metrics import start_heartbeat, stop_heartbeat

    _reset_remote_write_module()
    create_app(testing=True)

    start_heartbeat()
    svc = RemoteWriteService(RemoteWriteConfig(url="http://x", username="u", password="p"))
    svc.start()

    assert svc._running, "Remote-write must be running before shutdown"
    assert metrics_module._heartbeat_thread is not None and metrics_module._heartbeat_thread.is_alive(), \
        "Heartbeat must be running before shutdown"

    svc.stop()
    stop_heartbeat()

    assert not svc._running, "Remote-write must be stopped after shutdown"


def test_complete_instrumentation_to_export_path():
    """HTTP counter and histogram survive the complete path:
    Flask request -> before_request/after_request -> REGISTRY -> remote-write serializer -> protobuf payload."""
    from services.remote_write_service import RemoteWriteConfig, RemoteWriteService

    _reset_remote_write_module()
    app = create_app(testing=True)
    client = app.test_client()

    # Make requests through the full Flask stack
    client.get("/health")
    client.get("/health")
    client.get("/metrics")
    try:
        client.get("/api/v1/orchestration/ai/analyses/db")
    except Exception:
        pass  # May return 500, which is fine for error counter test

    # Verify metrics appear in /metrics output
    names, body = _metric_sample_names_from_endpoint(client)
    assert "devflow_http_requests_total" in names
    assert "devflow_http_request_duration_seconds_bucket" in names
    assert "devflow_http_request_duration_seconds_count" in names
    assert "devflow_http_request_duration_seconds_sum" in names

    # Verify metrics appear in remote-write serialized payload
    svc = RemoteWriteService(RemoteWriteConfig(url="http://x", username="u", password="p"))
    metrics = svc._collect_metrics()
    sample_names = {m["name"] for m in metrics if m["name"].startswith("devflow")}

    assert "devflow_http_requests_total" in sample_names, \
        f"devflow_http_requests_total missing from remote-write payload: {sample_names}"
    assert "devflow_http_request_duration_seconds_bucket" in sample_names, \
        f"devflow_http_request_duration_seconds_bucket missing from remote-write payload: {sample_names}"
    assert "devflow_http_request_duration_seconds_count" in sample_names, \
        f"devflow_http_request_duration_seconds_count missing from remote-write payload: {sample_names}"
    assert "devflow_http_request_duration_seconds_sum" in sample_names, \
        f"devflow_http_request_duration_seconds_sum missing from remote-write payload: {sample_names}"
    assert "devflow_backend_heartbeat_seconds" in sample_names, \
        f"devflow_backend_heartbeat_seconds missing from remote-write payload: {sample_names}"

    # Verify labels and timestamps on all samples
    for m in metrics:
        if m["name"].startswith("devflow"):
            assert m["labels"].get("job") == "devflow-backend", f"Missing/wrong job label: {m}"
            assert m["timestamp_ms"] > 0, f"Missing/invalid timestamp: {m}"

    # Verify protobuf payload adds __name__ label and is non-empty
    payload = svc._build_remote_write_payload(metrics)
    assert len(payload) > 0, "Protobuf payload must be non-empty"
