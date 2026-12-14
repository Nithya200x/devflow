import os
import sys
import pytest
from pathlib import Path

# Pin deterministic test environment BEFORE any test module imports app/config.
# This prevents local backend/.env values (e.g. Postgres URLs or cloud Prometheus/Grafana
# endpoints) from leaking into unit/route tests depending on collection order.
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-key-at-least-32-bytes-long")
os.environ.setdefault("FLASK_ENV", "testing")
os.environ.setdefault("AI_PROVIDER", "")
os.environ.setdefault("PROMETHEUS_URL", "")
os.environ.setdefault("GRAFANA_URL", "")
os.environ.setdefault("ALERTMANAGER_URL", "")

SRC_PATH = Path(__file__).resolve().parents[1] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

import importlib.util
if importlib.util.find_spec("flask_limiter") is None:
    raise RuntimeError("Activate backend\\.venv and run pip install -r requirements.txt")


@pytest.fixture(autouse=True)
def reset_orchestrator_singleton():
    """Reset the orchestrator singleton before each test to avoid state leakage."""
    from orchestration.services.orchestration_service import reset_orchestrator
    reset_orchestrator()
    yield
    reset_orchestrator()

