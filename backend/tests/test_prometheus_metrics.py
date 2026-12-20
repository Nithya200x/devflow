"""
Regression tests for the DevFlow Prometheus metrics pipeline.

Covers:
- TASK 1: registry consistency (HTTP instrumentation, /metrics endpoint and
  remote-write all collect from the same registry).
- TASK 3: remote-write serialization preserves sample.name (counter _total,
  histogram _bucket/_sum/_count/_created) and timestamps.
- TASK 4: application metrics are exported (HTTP, pipeline, deployment, AI,
  backend heartbeat).
- TASK 2: worker lifecycle (heartbeat and remote_write start/stop are idempotent).
"""
import os

from prometheus_client import REGISTRY

from app import create_app
from services.remote_write_service import (
    RemoteWriteConfig,
    RemoteWriteService,
    start_remote_write,
    stop_remote_write,
)
from utils.metrics import (
    PROMETHEUS_REGISTRY,
    record_ai_analysis,
    record_deployment,
    record_pipeline_execution,
    request_count,
    start_heartbeat,
    stop_heartbeat,
)


def _app_client():
    app = create_app(testing=True)
    return app, app.test_client()


def _metric_names_from_metrics_endpoint(client):
    resp = client.get("/metrics")
    assert resp.status_code == 200
    body = resp.data.decode()
    names = set()
    for line in body.splitlines():
        if line.startswith("# TYPE "):
            names.add(line.split()[2])
    return body, names


# ---------------------------------------------------------------------------
# TASK 1: registry consistency
# ---------------------------------------------------------------------------

def test_metrics_endpoint_uses_shared_registry():
    """The /metrics endpoint serializes PROMETHEUS_REGISTRY, which is the same
    registry remote-write and metrics_service collect from."""
    app, client = _app_client()
    client.get("/health")
    body, names = _metric_names_from_metrics_endpoint(client)
    assert "devflow_http_requests_total" in names
    assert "devflow_active_requests" in names
    # PROMETHEUS_REGISTRY IS the default REGISTRY used everywhere.
    assert PROMETHEUS_REGISTRY is REGISTRY


# ---------------------------------------------------------------------------
# TASK 4: application metrics exported
# ---------------------------------------------------------------------------

def test_application_metric_definitions_present():
    app, client = _app_client()
    body, names = _metric_names_from_metrics_endpoint(client)
    expected = {
        "devflow_http_requests_total",
        "devflow_http_request_duration_seconds",
        "devflow_http_errors_total",
        "devflow_active_requests",
        "devflow_pipeline_executions_total",
        "devflow_pipeline_execution_duration_seconds",
        "devflow_deployments_total",
        "devflow_deployment_duration_seconds",
        "devflow_ai_analysis_requests_total",
        "devflow_ai_analysis_duration_seconds",
        "devflow_backend_heartbeat_seconds",
    }
    missing = expected - names
    assert not missing, f"Missing metric definitions: {missing}"


def test_http_request_counter_increments_on_request():
    app, client = _app_client()
    labels = dict(method="GET", path="/health", http_status="200", job="devflow-backend")
    before = request_count.labels(**labels)._value.get()
    client.get("/health")
    after = request_count.labels(**labels)._value.get()
    assert after == before + 1


def test_active_requests_and_error_rate_metrics_exported():
    app, client = _app_client()
    body, _ = _metric_names_from_metrics_endpoint(client)
    assert "devflow_active_requests" in body
    assert "devflow_http_errors_total" in body


def test_pipeline_deployment_ai_recorders_export_metrics():
    record_pipeline_execution("github-actions", "success", duration=12.5)
    record_deployment("production", "success", duration=45.0)
    record_ai_analysis("groq", "llama-3.1-8b-instant", "success", duration=3.2)
    app, client = _app_client()
    body, names = _metric_names_from_metrics_endpoint(client)
    assert "devflow_pipeline_executions_total" in body
    assert "devflow_deployments_total" in body
    assert "devflow_ai_analysis_requests_total" in body


# ---------------------------------------------------------------------------
# TASK 3: remote-write serialization preserves sample names
# ---------------------------------------------------------------------------

def test_remote_write_uses_sample_name_not_metric_name():
    app, client = _app_client()
    client.get("/health")
    client.get("/health")
    svc = RemoteWriteService(RemoteWriteConfig(url="http://x", username="u", password="p"))
    metrics = svc._collect_metrics()
    devflow = [m for m in metrics if m["name"].startswith("devflow")]
    names = {m["name"] for m in devflow}
    # Histogram samples keep their real sample names.
    assert "devflow_http_request_duration_seconds_bucket" in names, names
    assert "devflow_http_request_duration_seconds_count" in names, names
    assert "devflow_http_request_duration_seconds_sum" in names, names
    assert "devflow_http_request_duration_seconds_created" in names, names
    # Counter keeps the _total suffix.
    assert "devflow_http_requests_total" in names, names
    # No sample pushed under the bare histogram family name.
    assert "devflow_http_request_duration_seconds" not in names, names
    # Every sample carries job label and a timestamp.
    for m in devflow:
        assert m["labels"].get("job") == "devflow-backend", m
        assert m["timestamp_ms"] > 0, m


def test_remote_write_payload_builds_protobuf():
    app, client = _app_client()
    client.get("/health")
    svc = RemoteWriteService(RemoteWriteConfig(url="http://x", username="u", password="p"))
    metrics = svc._collect_metrics()
    payload = svc._build_remote_write_payload(metrics)
    assert isinstance(payload, bytes)
    assert len(payload) > 0


# ---------------------------------------------------------------------------
# TASK 2: worker lifecycle (heartbeat / remote_write start/stop)
# ---------------------------------------------------------------------------

def test_heartbeat_start_stop_idempotent():
    start_heartbeat()
    start_heartbeat()  # second start must be a no-op
    stop_heartbeat()
    stop_heartbeat()  # second stop must be a no-op


def test_remote_write_start_stop_idempotent():
    start_remote_write()
    stop_remote_write()
    start_remote_write()
    stop_remote_write()


def test_remote_write_get_status_contains_diagnostics():
    svc = RemoteWriteService(RemoteWriteConfig(url="http://x", username="u", password="p"))
    status = svc.get_status()
    for key in ("pid", "registry", "push_count", "error_count", "running",
                "configured", "job_label", "last_push_timestamp"):
        assert key in status, status
    assert status["pid"] == os.getpid()
    assert status["registry"] == id(PROMETHEUS_REGISTRY)
