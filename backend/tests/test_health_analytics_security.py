import datetime
from unittest.mock import patch

import pytest
from flask_jwt_extended import create_access_token

from app import _enforce_strict_jwt_secret, create_app
from extensions import db
from models import ConnectedProject, Deployment, Incident, User
from services.repository_health_service import RepositoryHealthService


@pytest.fixture
def client_ctx():
    app = create_app(testing=True)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    with app.app_context():
        db.create_all()
        dev = User(name="Dev", email="d@example.com", username="sec_dev", role="developer")
        dev.set_password("StrongPass123")
        admin = User(name="Admin", email="a@example.com", username="sec_admin", role="admin")
        admin.set_password("StrongPass123")
        db.session.add_all([dev, admin])
        db.session.commit()

        proj = ConnectedProject(
            name="health-app",
            github_owner="sec_dev",
            github_repo="health-app",
            github_repo_id=777,
            full_name="sec_dev/health-app",
            connected_by="sec_dev",
        )
        db.session.add(proj)
        db.session.commit()

        now = datetime.datetime.now(datetime.timezone.utc)
        dep = Deployment(
            project_id=proj.id,
            repository="sec_dev/health-app",
            branch="main",
            environment="production",
            status="success",
            started_at=now - datetime.timedelta(seconds=45),
            completed_at=now,
            created_at=now,
        )
        inc = Incident(
            incident_id="INC-AN-1",
            title="High latency",
            status="open",
            severity="high",
            project_id=proj.id,
            created_at=now,
        )
        db.session.add_all([dep, inc])
        db.session.commit()

        dev_h = {"Authorization": f"Bearer {create_access_token(identity='sec_dev', additional_claims={'role': 'developer'})}"}
        admin_h = {"Authorization": f"Bearer {create_access_token(identity='sec_admin', additional_claims={'role': 'admin'})}"}
        yield app.test_client(), dev_h, admin_h, proj.id, dep.id
        db.session.remove()
        db.drop_all()


def test_repository_health_service_and_routes(client_ctx):
    client, dev_h, _, project_id, _ = client_ctx
    hs = RepositoryHealthService()
    overview = {
        "github": {"connected": True, "open_prs": 1, "latest_commit_date": datetime.datetime.now(datetime.timezone.utc).isoformat()},
        "docker": {"connected": True, "running": True},
        "kubernetes": {"connected": True, "ready_pods": 2, "total_pods": 2},
        "prometheus": {"connected": True, "healthy": True},
        "grafana": {"connected": True},
        "incidents": {"open_count": 0, "total_count": 1, "resolution_rate": 1.0, "has_rca": True},
        "deployments": [{"status": "success"}],
    }
    res1 = hs.calculate_score(project_id, overview)
    assert 0 <= res1["score"] <= 100
    assert hs.calculate_score(project_id, overview)["calculated_at"] == res1["calculated_at"]
    hs.invalidate(project_id)

    route_list = client.get("/api/v1/health/score", headers=dev_h)
    assert route_list.status_code == 200
    assert len(route_list.get_json()["scores"]) == 1

    route_one = client.get(f"/api/v1/health/score/{project_id}", headers=dev_h)
    assert route_one.status_code == 200
    assert "breakdown" in route_one.get_json()


def test_analytics_dashboard_on_sqlite_with_durations(client_ctx):
    client, dev_h, _, _, _ = client_ctx
    with patch("routes.analytics.prometheus_service.instant_query", return_value={"status": "success", "data": {"result": []}}):
        res = client.get("/api/v1/analytics/dashboard?days=7", headers=dev_h)
    assert res.status_code == 200
    data = res.get_json()
    assert data["totalDeployments"] == 1
    assert data["avgDeploymentDuration"] == 45.0
    assert data["totalIncidents"] == 1


def test_alertmanager_webhook_auth_secret(client_ctx, monkeypatch):
    client, _, _, _, _ = client_ctx
    monkeypatch.setenv("ALERTMANAGER_WEBHOOK_SECRET", "super-webhook-secret")

    payload = {"alerts": [{"status": "firing", "labels": {"alertname": "HighCPU", "severity": "warning"}}]}

    assert client.post("/api/v1/alertmanager/webhook", json=payload).status_code == 401
    assert client.post(
        "/api/v1/alertmanager/webhook",
        json=payload,
        headers={"X-DevFlow-Webhook-Secret": "wrong"},
    ).status_code == 401

    with patch("orchestration.ai.service.trigger_ai_analysis"):
        ok_hdr = client.post(
            "/api/v1/alertmanager/webhook",
            json=payload,
            headers={"X-DevFlow-Webhook-Secret": "super-webhook-secret"},
        )
        assert ok_hdr.status_code == 200

        ok_qs = client.post("/api/v1/alertmanager/webhook?secret=super-webhook-secret", json=payload)
        assert ok_qs.status_code == 200


def test_rbac_on_rollback_and_silence_delete(client_ctx):
    client, dev_h, admin_h, _, dep_id = client_ctx

    assert client.post(f"/api/v1/deployments/{dep_id}/rollback", headers=dev_h).status_code == 403
    assert client.delete("/api/v1/alertmanager/silences/sil-1", headers=dev_h).status_code == 403

    with patch("routes.alertmanager._am.expire_silence", return_value=True):
        assert client.delete("/api/v1/alertmanager/silences/sil-1", headers=admin_h).status_code == 200


def test_strict_jwt_secret_refuses_default_in_production(monkeypatch):
    monkeypatch.setenv("FLASK_ENV", "production")
    monkeypatch.setenv("FLASK_DEBUG", "false")
    from config.config import Config
    monkeypatch.setattr(Config, "JWT_SECRET_KEY", "devflow-super-secret-key-change-in-prod")
    with pytest.raises(RuntimeError):
        _enforce_strict_jwt_secret(testing=False)


def test_diagnostics_github_check_not_configured():
    """Test that GitHub diagnostics check returns not_configured when no token."""
    from routes.diagnostics import _check_github
    from app import create_app
    
    app = create_app(testing=True)
    with app.test_request_context("/"):
        with app.app_context():
            result = _check_github()
            assert result["connected"] is False
            assert result["status"] == "not_configured"
            assert "not configured" in result["detail"].lower()
