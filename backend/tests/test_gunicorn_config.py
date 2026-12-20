"""
Regression tests for Gunicorn configuration (Task 1).

Verifies Gunicorn loads the intended configuration and starts exactly one
remote-write worker per serving process (single worker so Prometheus counters
are not split across processes).

Hook signatures are verified against Gunicorn 21.2.0:
- post_worker_init(worker)        -> arity 1
- worker_exit(server, worker)     -> arity 2
"""
import importlib.util
import inspect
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


def test_post_worker_init_arity_is_one():
    """Gunicorn 21.2.0 validates post_worker_init with validate_callable(1)."""
    sig = inspect.signature(gc.post_worker_init)
    assert len(sig.parameters) == 1, sig
    assert "worker" in sig.parameters, sig


def test_worker_exit_arity_is_two():
    """Gunicorn 21.2.0 validates worker_exit with validate_callable(2)."""
    sig = inspect.signature(gc.worker_exit)
    assert len(sig.parameters) == 2, sig
    params = list(sig.parameters.keys())
    assert params == ["server", "worker"], params


def test_post_worker_init_can_be_called_with_worker_only():
    """post_worker_init must be invokable with a single worker argument."""
    class FakeWorker:
        pid = 9999
        log = MagicMock()

    gc.post_worker_init(FakeWorker())
    FakeWorker.log.info.assert_called()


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
