import os
import time
import threading
import logging

from flask import request
from prometheus_client import (
    Counter,
    Gauge,
    Histogram,
    REGISTRY,
    generate_latest,
)
from prometheus_client import CONTENT_TYPE_LATEST

logger = logging.getLogger(__name__)

# Single shared Prometheus registry. HTTP instrumentation, the /metrics endpoint,
# metrics_service and the remote-write service all collect from this SAME registry.
# Using one registry is what makes DevFlow custom metrics visible to remote-write;
# splitting metrics across registries was the root cause of custom metrics being
# absent from Grafana Cloud while default Python/process metrics were present.
PROMETHEUS_REGISTRY = REGISTRY

JOB_LABEL = os.getenv("PROMETHEUS_JOB_LABEL", "devflow-backend")

# ---------------------------------------------------------------------------
# HTTP instrumentation (reused by the /metrics endpoint and remote-write)
# ---------------------------------------------------------------------------

request_count = Counter(
    "devflow_http_requests_total",
    "Total HTTP requests",
    ["method", "path", "http_status", "job"],
    registry=PROMETHEUS_REGISTRY,
)

request_duration = Histogram(
    "devflow_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path", "job"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
    registry=PROMETHEUS_REGISTRY,
)

error_count = Counter(
    "devflow_http_errors_total",
    "Total HTTP errors (status >= 400)",
    ["method", "path", "http_status", "job"],
    registry=PROMETHEUS_REGISTRY,
)

active_requests = Gauge(
    "devflow_active_requests",
    "Currently active HTTP requests",
    ["job"],
    registry=PROMETHEUS_REGISTRY,
)

# ---------------------------------------------------------------------------
# Application metrics (real instrumentation, no fabricated values)
# ---------------------------------------------------------------------------

pipeline_executions_total = Counter(
    "devflow_pipeline_executions_total",
    "Total pipeline executions",
    ["pipeline", "status", "job"],
    registry=PROMETHEUS_REGISTRY,
)

pipeline_execution_duration_seconds = Histogram(
    "devflow_pipeline_execution_duration_seconds",
    "Pipeline execution duration in seconds",
    ["pipeline", "job"],
    buckets=(0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0, 600.0),
    registry=PROMETHEUS_REGISTRY,
)

deployments_total = Counter(
    "devflow_deployments_total",
    "Total deployments",
    ["environment", "status", "job"],
    registry=PROMETHEUS_REGISTRY,
)

deployment_duration_seconds = Histogram(
    "devflow_deployment_duration_seconds",
    "Deployment duration in seconds",
    ["environment", "status", "job"],
    buckets=(1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0, 600.0, 1800.0, 3600.0),
    registry=PROMETHEUS_REGISTRY,
)

ai_analysis_requests_total = Counter(
    "devflow_ai_analysis_requests_total",
    "Total AI analysis requests",
    ["provider", "model", "status", "job"],
    registry=PROMETHEUS_REGISTRY,
)

ai_analysis_duration_seconds = Histogram(
    "devflow_ai_analysis_duration_seconds",
    "AI analysis duration in seconds",
    ["provider", "model", "job"],
    buckets=(0.5, 1.0, 2.5, 5.0, 10.0, 20.0, 30.0, 60.0, 120.0, 300.0),
    registry=PROMETHEUS_REGISTRY,
)

# Application heartbeat: a Unix timestamp that changes on every request, so it is
# a real liveness signal (not a constant up=1) and is not used to claim external
# availability of any third-party service.
backend_heartbeat = Gauge(
    "devflow_backend_heartbeat_seconds",
    "Unix timestamp of the most recent backend heartbeat (backend liveness)",
    ["job"],
    registry=PROMETHEUS_REGISTRY,
)

# ---------------------------------------------------------------------------
# Heartbeat background thread
# ---------------------------------------------------------------------------

_heartbeat_stop = threading.Event()
_heartbeat_thread = None


def _heartbeat_loop():
    while not _heartbeat_stop.wait(15):
        try:
            backend_heartbeat.labels(job=JOB_LABEL).set(time.time())
        except Exception:
            logger.debug("Heartbeat update failed", exc_info=True)


def start_heartbeat():
    """Start the background heartbeat thread (idempotent)."""
    global _heartbeat_thread
    if _heartbeat_thread is not None and _heartbeat_thread.is_alive():
        return
    _heartbeat_stop.clear()
    _heartbeat_thread = threading.Thread(target=_heartbeat_loop, daemon=True)
    _heartbeat_thread.start()
    logger.info("Backend heartbeat started (pid=%s, job=%s)", os.getpid(), JOB_LABEL)


def stop_heartbeat():
    """Stop the background heartbeat thread (idempotent)."""
    _heartbeat_stop.set()
    if _heartbeat_thread is not None:
        _heartbeat_thread.join(timeout=5)
    logger.info("Backend heartbeat stopped (pid=%s)", os.getpid())


# ---------------------------------------------------------------------------
# Application metric recorders
# ---------------------------------------------------------------------------

def record_pipeline_execution(pipeline, status, duration=None):
    """Record a pipeline execution (real values only)."""
    pipeline_executions_total.labels(pipeline=pipeline, status=status, job=JOB_LABEL).inc()
    if duration is not None:
        pipeline_execution_duration_seconds.labels(pipeline=pipeline, job=JOB_LABEL).observe(duration)


def record_deployment(environment, status, duration=None):
    """Record a deployment (real values only)."""
    deployments_total.labels(environment=environment, status=status, job=JOB_LABEL).inc()
    if duration is not None:
        deployment_duration_seconds.labels(environment=environment, status=status, job=JOB_LABEL).observe(duration)


def record_ai_analysis(provider, model, status, duration=None):
    """Record an AI analysis request (real values only)."""
    ai_analysis_requests_total.labels(provider=provider, model=model, status=status, job=JOB_LABEL).inc()
    if duration is not None:
        ai_analysis_duration_seconds.labels(provider=provider, model=model, job=JOB_LABEL).observe(duration)


# ---------------------------------------------------------------------------
# Flask instrumentation
# ---------------------------------------------------------------------------

def register_metrics(app):
    @app.before_request
    def before_request():
        request._prom_start_time = time.monotonic()
        active_requests.labels(job=JOB_LABEL).inc()
        backend_heartbeat.labels(job=JOB_LABEL).set(time.time())

    @app.after_request
    def after_request(response):
        dt = time.monotonic() - request._prom_start_time
        method = request.method
        path = request.path
        status = response.status_code

        request_count.labels(method=method, path=path, http_status=status, job=JOB_LABEL).inc()
        request_duration.labels(method=method, path=path, job=JOB_LABEL).observe(dt)

        if status >= 400:
            error_count.labels(method=method, path=path, http_status=status, job=JOB_LABEL).inc()

        active_requests.labels(job=JOB_LABEL).dec()
        return response

    @app.route("/metrics")
    def metrics():
        return generate_latest(PROMETHEUS_REGISTRY), 200, {"Content-Type": CONTENT_TYPE_LATEST}

    start_heartbeat()

    logger.info(
        "Prometheus instrumentation registered (pid=%s, registry=%s, job=%s)",
        os.getpid(),
        id(PROMETHEUS_REGISTRY),
        JOB_LABEL,
    )
