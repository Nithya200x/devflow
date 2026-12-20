"""Gunicorn configuration for the DevFlow backend.

DevFlow runs a single worker (see render.yaml --workers 1) so Prometheus custom
metrics are not split across processes. Each worker owns its own registry and its
own remote-write push thread.

Monitoring services (heartbeat, metrics sampler, remote-write) are started in
post_worker_init AFTER the worker has forked from the master. This ensures each
worker pushes metrics from its OWN registry, which is updated by the worker's
own HTTP request instrumentation. Starting these threads in the master process
(which create_app() used to do) caused the master to push stale metrics while
the worker's registry was never exported.

Gunicorn 21.2.0 callback signatures:
  post_worker_init(worker)   - one argument
  worker_exit(server, worker) - two arguments
"""

import os

bind = "0.0.0.0:" + os.getenv("PORT", "5000")
workers = int(os.getenv("WEB_CONCURRENCY", "1"))
timeout = int(os.getenv("WEB_TIMEOUT", "120"))
graceful_timeout = int(os.getenv("WEB_GRACEFUL_TIMEOUT", "30"))
max_requests = int(os.getenv("WEB_MAX_REQUESTS", "0"))
max_requests_jitter = int(os.getenv("WEB_MAX_REQUESTS_JITTER", "0"))

# Log to stdout/stderr so Render captures the logs.
accesslog = "-"
errorlog = "-"
loglevel = os.getenv("WEB_LOGLEVEL", "info")
capture_output = True
enable_stdio_inheritance = True


def post_worker_init(worker):
    """Start per-worker monitoring services after fork.

    Runs inside each Gunicorn worker process (PID differs from master).
    Starts heartbeat, metrics sampler, and remote-write using the worker's
    own Prometheus registry, which is updated by the worker's Flask
    before_request/after_request instrumentation.
    """
    worker.log.info(
        "Gunicorn worker initialized pid=%s worker=%s starting monitoring services",
        os.getpid(),
        worker.pid,
    )
    try:
        from services.remote_write_service import start_remote_write
        from services.metrics_service import start_metrics_sampler
        from utils.metrics import start_heartbeat

        start_heartbeat()
        start_metrics_sampler()
        start_remote_write()

        worker.log.info(
            "Gunicorn worker monitoring services started pid=%s worker=%s",
            os.getpid(),
            worker.pid,
        )
    except Exception as exc:  # pragma: no cover - best-effort startup
        worker.log.error("Error starting monitoring services: %s", exc)


def worker_exit(server, worker):
    """Stop per-worker monitoring services on graceful worker shutdown."""
    try:
        from services.remote_write_service import stop_remote_write
        from utils.metrics import stop_heartbeat

        stop_remote_write()
        stop_heartbeat()
        server.log.info(
            "Gunicorn worker exiting pid=%s worker=%s (metrics services stopped)",
            os.getpid(),
            worker.pid,
        )
    except Exception as exc:  # pragma: no cover - best-effort cleanup
        server.log.error("Error stopping metrics services in worker_exit: %s", exc)
