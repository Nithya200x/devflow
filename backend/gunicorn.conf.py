"""Gunicorn configuration for the DevFlow backend.

DevFlow runs a single worker (see render.yaml --workers 1) so Prometheus custom
metrics are not split across processes. Each worker owns its own registry and its
own remote-write push thread, which is started in create_app() and stopped here
on worker_exit for graceful shutdown.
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
    """Log worker initialization (Gunicorn 21.2.0 arity: 1 -> worker only)."""
    worker.log.info(
        "Gunicorn worker initialized pid=%s worker=%s registry=%s",
        os.getpid(),
        worker.pid,
        id(__import__("prometheus_client", fromlist=["REGISTRY"]).REGISTRY),
    )


def worker_exit(server, worker):
    """Stop per-worker metrics services on graceful worker shutdown."""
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
