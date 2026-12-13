from unittest.mock import patch

import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import User
from utils.encryption import encrypt_token


@pytest.fixture
def app_client():
    app = create_app(testing=True)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    with app.app_context():
        db.create_all()
        dev = User(name="Dev", email="dev@example.com", username="route_dev", role="developer")
        dev.set_password("StrongPass123")
        dev.github_token = encrypt_token("ghp_test_token_123")
        dev.github_username = "route_dev"
        admin = User(name="Admin", email="admin@example.com", username="route_admin", role="admin")
        admin.set_password("StrongPass123")
        db.session.add_all([dev, admin])
        db.session.commit()

        dev_token = create_access_token(identity="route_dev", additional_claims={"role": "developer"})
        admin_token = create_access_token(identity="route_admin", additional_claims={"role": "admin"})
        yield (
            app.test_client(),
            {"Authorization": f"Bearer {dev_token}"},
            {"Authorization": f"Bearer {admin_token}"},
            app,
        )
        db.session.remove()
        db.drop_all()


def test_projects_routes_crud_overview_timeline_health(app_client):
    client, headers, _, _ = app_client

    with patch("services.github_service.GitHubService.get_repo", return_value={
        "id": 9001,
        "full_name": "route_dev/demo-app",
        "description": "Demo repo",
        "html_url": "https://github.com/route_dev/demo-app",
        "clone_url": "https://github.com/route_dev/demo-app.git",
        "default_branch": "main",
        "private": False,
        "language": "Python",
        "stargazers_count": 5,
        "forks_count": 1,
    }), patch("services.github_service.GitHubService.get_topics", return_value=["devops"]):
        res = client.post("/api/v1/projects", json={"owner": "route_dev", "name": "demo-app"}, headers=headers)
        assert res.status_code == 201
        project_id = res.get_json()["id"]

    list_res = client.get("/api/v1/projects", headers=headers)
    assert list_res.status_code == 200
    assert any(p["id"] == project_id for p in list_res.get_json())

    with patch("services.github_service.GitHubService.get_commits", return_value=[
        {"sha": "abcdef123456", "commit": {"message": "init", "author": {"name": "Dev", "date": "2026-12-01T10:00:00Z"}}}
    ]), patch("services.github_service.GitHubService.get_branches", return_value=[{"name": "main"}]), \
        patch("services.github_service.GitHubService.get_pull_requests", return_value=[]), \
        patch("services.github_service.GitHubService.get_repo_stats", return_value={"repo": {"stargazers_count": 5, "forks_count": 1, "language": "Python"}}):
        ov_res = client.get(f"/api/v1/projects/{project_id}/overview", headers=headers)
        assert ov_res.status_code == 200
        assert ov_res.get_json()["project"]["name"] == "demo-app"

        tl_res = client.get(f"/api/v1/projects/{project_id}/timeline", headers=headers)
        assert tl_res.status_code == 200
        assert "events" in tl_res.get_json()

    health_res = client.get(f"/api/v1/projects/{project_id}/health", headers=headers)
    assert health_res.status_code == 200
    assert "checks" in health_res.get_json()

    del_res = client.delete(f"/api/v1/projects/{project_id}", headers=headers)
    assert del_res.status_code == 200
    assert client.get(f"/api/v1/projects/{project_id}/overview", headers=headers).status_code == 404


def test_github_routes_status_repos_commits_branches_pulls(app_client):
    client, headers, _, _ = app_client

    status_res = client.get("/api/v1/github/status", headers=headers)
    assert status_res.status_code == 200
    assert status_res.get_json()["connected"] is True

    with patch("services.github_service.GitHubService.get_repo", return_value={
        "id": 9002,
        "full_name": "route_dev/api-svc",
        "description": "API",
        "html_url": "https://github.com/route_dev/api-svc",
        "clone_url": "https://github.com/route_dev/api-svc.git",
        "default_branch": "main",
        "private": False,
        "language": "TypeScript",
        "stargazers_count": 3,
        "forks_count": 0,
    }), patch("services.github_service.GitHubService.get_topics", return_value=[]), \
        patch("services.github_service.GitHubService.get_commits", return_value=[
            {"sha": "111222333", "html_url": "https://github.com/route_dev/api-svc/commit/111222333", "commit": {"message": "feat: api", "author": {"name": "Dev", "email": "dev@example.com", "date": "2026-12-01T10:00:00Z"}}}
        ]) as mock_commits, \
        patch("services.github_service.GitHubService.get_branches", return_value=[{"name": "main", "protected": True, "commit": {"sha": "111222333"}}]), \
        patch("services.github_service.GitHubService.get_pull_requests", return_value=[]), \
        patch("services.github_service.GitHubService.get_contributors", return_value=[{"login": "route_dev", "avatar_url": "https://avatars.example/1", "contributions": 10, "html_url": "https://github.com/route_dev"}]):
        conn = client.post("/api/v1/github/repositories", json={"owner": "route_dev", "name": "api-svc"}, headers=headers)
        assert conn.status_code in (200, 201)
        repo_db_id = conn.get_json()["id"]

        commits_res = client.get(f"/api/v1/github/repositories/{repo_db_id}/commits?branch=develop", headers=headers)
        assert commits_res.status_code == 200
        assert mock_commits.call_args.kwargs.get("sha") == "develop"

        branches_res = client.get(f"/api/v1/github/repositories/{repo_db_id}/branches", headers=headers)
        assert branches_res.status_code == 200
        assert branches_res.get_json()[0]["name"] == "main"

        pulls_res = client.get(f"/api/v1/github/repositories/{repo_db_id}/pulls?state=open", headers=headers)
        assert pulls_res.status_code == 200

        contrib_res = client.get(f"/api/v1/github/repositories/{repo_db_id}/contributors", headers=headers)
        assert contrib_res.status_code == 200

        dash_res = client.get("/api/v1/github/dashboard", headers=headers)
        assert dash_res.status_code == 200


def test_legacy_incidents_routes(app_client):
    client, headers, _, _ = app_client

    create_res = client.post("/api/v1/incidents", json={"title": "Legacy outage", "severity": "high"}, headers=headers)
    assert create_res.status_code == 201
    inc_id = create_res.get_json()["id"]

    list_res = client.get("/api/v1/incidents", headers=headers)
    assert list_res.status_code == 200
    assert any(i["id"] == inc_id for i in list_res.get_json())

    patch_res = client.patch(f"/api/v1/incidents/{inc_id}", json={"status": "resolved"}, headers=headers)
    assert patch_res.status_code == 200


def test_orchestration_http_routes(app_client):
    client, headers, admin_headers, _ = app_client

    # Validation error (empty body)
    assert client.post("/api/v1/orchestration/events", json={}, headers=headers).status_code == 400
    # Unknown event type
    assert client.post("/api/v1/orchestration/events", json={"event_type": "NON_EXISTENT"}, headers=headers).status_code == 400
    # Missing required metadata for DEPLOYMENT_FAILED
    bad_meta = client.post("/api/v1/orchestration/events", json={"event_type": "DEPLOYMENT_FAILED", "metadata": {}}, headers=headers)
    assert bad_meta.status_code == 400
    assert "required_metadata" in bad_meta.get_json()

    with patch("orchestration.ai.service.trigger_ai_analysis"):
        ev_res = client.post(
            "/api/v1/orchestration/events",
            json={
                "event_type": "DEPLOYMENT_FAILED",
                "metadata": {"deployment_id": "dep-99", "reason": "health check timeout", "repository": "acme/web"},
            },
            headers=headers,
        )
        assert ev_res.status_code == 202
        body = ev_res.get_json()
        assert body["incident_created"] is True
        inc_id = body["incident_id"]

    assert client.get("/api/v1/orchestration/incidents", headers=headers).status_code == 200
    assert client.get(f"/api/v1/orchestration/incidents/{inc_id}", headers=headers).status_code == 200
    assert client.get("/api/v1/orchestration/incidents/INC-MISSING", headers=headers).status_code == 404
    assert client.get("/api/v1/orchestration/dashboard", headers=headers).status_code == 200
    assert client.get("/api/v1/orchestration/history", headers=headers).status_code == 200
    assert "collectors" in client.get("/api/v1/orchestration/collectors", headers=headers).get_json()
    assert "rules" in client.get("/api/v1/orchestration/severity/rules", headers=headers).get_json()
    assert client.get(f"/api/v1/orchestration/incidents/{inc_id}/analysis", headers=headers).status_code == 200
    assert client.get("/api/v1/orchestration/ai/analyses", headers=headers).status_code == 200
    assert client.get("/api/v1/orchestration/ai/analyses/db", headers=headers).status_code == 200

    resolve_res = client.post(f"/api/v1/orchestration/incidents/{inc_id}/resolve", json={"notes": "rolled back"}, headers=headers)
    assert resolve_res.status_code == 200
    assert resolve_res.get_json()["incident"]["status"] == "resolved"

    # Detector config RBAC
    assert client.patch("/api/v1/orchestration/detector/config/high_error_rate", json={"enabled": False}, headers=headers).status_code == 403
    assert client.patch("/api/v1/orchestration/detector/config/high_error_rate", json={"enabled": False}, headers=admin_headers).status_code == 200
