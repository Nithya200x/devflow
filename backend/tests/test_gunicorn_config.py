"""
Regression tests for Gunicorn configuration (Task 1).

Verifies Gunicorn loads the intended configuration and starts exactly one
remote-write worker per serving process (single worker so Prometheus counters
are not split across processes).
"""
import importlib.util
import os
from unittest.mock import MagicMock

# gunicorn.conf.py lives in backend/ (not backend/src) and has a dot in its name,
# so load it via importlib from the file path.

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONF_PATH = os.path.join(BACKEND_DIR, "gunicorn.conf.py")
spec = importlib.util.spec_from_file_location("gunicorn_conf", CONF_PATH)
gc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gc)


def test_gunicorn_config_uses_single_worker():
    # workers default (WEB_CONCURRENCY) = 1
    assert gc.workers == 1


def test_gunicorn_config_has_worker_hooks():
    assert callable(gc.post_worker_init)
    assert callable(gc.worker_exit)


def test_gunicorn_worker_exit_stops_metrics_services(monkeypatch):
    stopped = {"remote_write": False, "heartbeat": False}

    class FakeWorker:
        pid = 1234

    class FakeServer:
        log = MagicMock()

    # worker_exit imports stop_remote_write / stop_heartbeat lazily, so patch
    # the source modules before invoking worker_exit.
    monkeypatch.setattr(
        "services.remote_write_service.stop_remote_write",
        lambda: stopped.__setitem__("remote_write", True),
    )
    monkeypatch.setattr(
        "utils.metrics.stop_heartbeat",
        lambda: stopped.__setitem__("heartbeat", True),
    )

    gc.worker_exit(FakeServer(), FakeWorker())
    assert stopped["remote_write"] is True
    assert stopped["heartbeat"] is True


def test_bind_reads_port_env(monkeypatch):
    monkeypatch.setenv("PORT", "9090")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert "9090" in mod.bind
    monkeypatch.delenv("PORT", raising=False)
    mod2 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod2)
    assert "5000" in mod2.bind
