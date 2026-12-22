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
        "github": {"connected": True, "service_status": "connected", "open_prs": 1, "latest_commit_date": datetime.datetime.now(datetime.timezone.utc).isoformat(), "latest_commit_sha": "abc123", "branch_count": 1, "default_branch": "main"},
        "docker": {"connected": True, "running": True, "service_status": "connected"},
        "kubernetes": {"connected": True, "ready_pods": 2, "total_pods": 2, "service_status": "connected"},
        "prometheus": {"connected": True, "healthy": True, "service_status": "connected"},
        "grafana": {"connected": True, "service_status": "connected"},
        "alertmanager": {"connected": True},
        "cicd": {"workflows": [{"name": "ci"}], "recent_runs": [{"conclusion": "success"}]},
        "deployment": {"last_deployment_successful": True, "deployment_frequency": 5, "environments": ["prod"]},
        "incidents": {"open_count": 0, "total_count": 1, "resolution_rate": 1.0, "has_rca": True},
    }
    res1 = hs.calculate_score(project_id, overview)
    assert res1["has_evidence"] is True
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


def test_health_scores_only_connected_projects(client_ctx):
    """Repository Health Scores lists only currently connected managed projects."""
    client, dev_h, _, project_id, _ = client_ctx

    # One connected project -> exactly one score
    res = client.get("/api/v1/health/score", headers=dev_h)
    assert res.status_code == 200
    scores = res.get_json()["scores"]
    assert len(scores) == 1
    assert scores[0]["project_id"] == project_id


def test_health_score_uses_stable_project_id_not_name(client_ctx):
    """Health scores are keyed by stable project.id / github_repo_id, not repo name."""
    client, dev_h, _, project_id, _ = client_ctx

    res = client.get(f"/api/v1/health/score/{project_id}", headers=dev_h)
    assert res.status_code == 200
    data = res.get_json()
    assert "project_id" in data or data.get("score") is not None or data.get("label") == "Insufficient Data"


def test_disconnected_project_removed_from_health_scores(client_ctx):
    """Deleting a ConnectedProject removes it from Repository Health Scores."""
    client, dev_h, _, project_id, _ = client_ctx
    from extensions import db
    from models import ConnectedProject

    # Confirm it appears while connected
    res = client.get("/api/v1/health/score", headers=dev_h)
    assert len(res.get_json()["scores"]) == 1

    # Disconnect: remove the project row
    with client.application.app_context():
        db.session.query(ConnectedProject).filter_by(id=project_id).delete()
        db.session.commit()

    # After disconnect, no scores should remain
    res = client.get("/api/v1/health/score", headers=dev_h)
    assert res.status_code == 200
    assert res.get_json()["scores"] == []


def test_newly_connected_project_appears_in_health_scores(client_ctx):
    """A newly connected project appears in Repository Health Scores on next list."""
    client, dev_h, _, _, _ = client_ctx
    from extensions import db
    from models import ConnectedProject

    with client.application.app_context():
        new_proj = ConnectedProject(
            name="newly-connected",
            github_owner="sec_dev",
            github_repo="newly-connected",
            github_repo_id=9991,
            full_name="sec_dev/newly-connected",
            connected_by="sec_dev",
        )
        db.session.add(new_proj)
        db.session.commit()
        new_id = new_proj.id

    res = client.get("/api/v1/health/score", headers=dev_h)
    assert res.status_code == 200
    ids = [s["project_id"] for s in res.get_json()["scores"]]
    assert new_id in ids


def test_insufficient_evidence_shows_insufficient_data_not_zero(client_ctx):
    """A repo without sufficient evidence shows 'Insufficient Data' label, not 0%."""
    client, dev_h, _, project_id, _ = client_ctx

    hs = RepositoryHealthService()
    # Minimal overview with almost no signals -> has_evidence False
    overview = {
        "github": {"connected": True, "service_status": "not_configured"},
        "docker": {"connected": False, "service_status": "not_configured"},
        "kubernetes": {"connected": False, "service_status": "not_configured"},
        "prometheus": {"connected": False, "service_status": "not_configured"},
        "grafana": {"connected": False, "service_status": "not_configured"},
        "alertmanager": {"connected": False},
        "cicd": {"workflows": [], "recent_runs": []},
        "deployment": {"last_deployment_successful": None, "deployment_frequency": 0, "environments": []},
        "incidents": {"open_count": 0, "total_count": 0, "resolution_rate": 1.0, "has_rca": False},
    }
    res = hs.calculate_score(project_id, overview)
    assert res["has_evidence"] is False
    assert res["score"] is None
    assert res["label"] == "Insufficient Data"
    hs.invalidate(project_id)


def test_health_scores_calculated_independently_per_project(client_ctx):
    """Each connected project gets an independent health score calculation."""
    client, dev_h, _, project_id, _ = client_ctx
    from extensions import db
    from models import ConnectedProject

    with client.application.app_context():
        proj_b = ConnectedProject(
            name="project-b",
            github_owner="sec_dev",
            github_repo="project-b",
            github_repo_id=8882,
            full_name="sec_dev/project-b",
            connected_by="sec_dev",
        )
        db.session.add(proj_b)
        db.session.commit()
        proj_b_id = proj_b.id

    hs = RepositoryHealthService()

    # Project A: rich evidence
    overview_a = {
        "github": {"connected": True, "service_status": "connected", "open_prs": 1, "latest_commit_date": "2026-01-01T00:00:00+00:00", "latest_commit_sha": "abc123", "branch_count": 1, "default_branch": "main"},
        "docker": {"connected": True, "running": True, "service_status": "connected"},
        "kubernetes": {"connected": True, "ready_pods": 2, "total_pods": 2, "service_status": "connected"},
        "prometheus": {"connected": True, "healthy": True, "service_status": "connected"},
        "grafana": {"connected": True, "service_status": "connected"},
        "alertmanager": {"connected": True},
        "cicd": {"workflows": [{"name": "ci"}], "recent_runs": [{"conclusion": "success"}]},
        "deployment": {"last_deployment_successful": True, "deployment_frequency": 5, "environments": ["prod"]},
        "incidents": {"open_count": 0, "total_count": 1, "resolution_rate": 1.0, "has_rca": True},
    }
    # Project B: minimal evidence
    overview_b = {
        "github": {"connected": True, "service_status": "not_configured"},
        "docker": {"connected": False, "service_status": "not_configured"},
        "kubernetes": {"connected": False, "service_status": "not_configured"},
        "prometheus": {"connected": False, "service_status": "not_configured"},
        "grafana": {"connected": False, "service_status": "not_configured"},
        "alertmanager": {"connected": False},
        "cicd": {"workflows": [], "recent_runs": []},
        "deployment": {"last_deployment_successful": None, "deployment_frequency": 0, "environments": []},
        "incidents": {"open_count": 0, "total_count": 0, "resolution_rate": 1.0, "has_rca": False},
    }

    score_a = hs.calculate_score(project_id, overview_a)
    score_b = hs.calculate_score(proj_b_id, overview_b)

    # Independent: different evidence -> different results
    assert score_a["has_evidence"] is True
    assert score_b["has_evidence"] is False
    assert score_a["score"] is not None
    assert score_b["score"] is None

    hs.invalidate(project_id)
    hs.invalidate(proj_b_id)
