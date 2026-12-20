import importlib.util
import os
import sys
import types
from unittest.mock import MagicMock

import pytest


CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "gunicorn.conf.py",
)


def _load_config():
    spec = importlib.util.spec_from_file_location("devflow_gunicorn_conf_test", CONFIG_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def fake_monitoring_modules(monkeypatch):
    remote_write = types.ModuleType("services.remote_write_service")
    remote_write.start_remote_write = MagicMock(name="start_remote_write")
    remote_write.stop_remote_write = MagicMock(name="stop_remote_write")

    metrics_service = types.ModuleType("services.metrics_service")
    metrics_service.start_metrics_sampler = MagicMock(name="start_metrics_sampler")

    metrics = types.ModuleType("utils.metrics")
    metrics.start_heartbeat = MagicMock(name="start_heartbeat")
    metrics.stop_heartbeat = MagicMock(name="stop_heartbeat")

    monkeypatch.setitem(sys.modules, "services.remote_write_service", remote_write)
    monkeypatch.setitem(sys.modules, "services.metrics_service", metrics_service)
    monkeypatch.setitem(sys.modules, "utils.metrics", metrics)
    return remote_write, metrics_service, metrics


def test_post_worker_init_starts_monitoring_inside_each_worker(fake_monitoring_modules):
    remote_write, metrics_service, metrics = fake_monitoring_modules
    config = _load_config()
    worker = MagicMock()
    worker.pid = 4321
    worker.log.info = MagicMock()
    worker.log.error = MagicMock()

    config.post_worker_init(worker)

    metrics.start_heartbeat.assert_called_once_with()
    metrics_service.start_metrics_sampler.assert_called_once_with()
    remote_write.start_remote_write.assert_called_once_with()
    worker.log.error.assert_not_called()


def test_worker_exit_stops_monitoring_cleanup(fake_monitoring_modules):
    remote_write, metrics_service, metrics = fake_monitoring_modules
    config = _load_config()
    server = MagicMock()
    server.log.info = MagicMock()
    server.log.error = MagicMock()
    worker = MagicMock()
    worker.pid = 4321

    config.worker_exit(server, worker)

    remote_write.stop_remote_write.assert_called_once_with()
    metrics.stop_heartbeat.assert_called_once_with()
    server.log.error.assert_not_called()