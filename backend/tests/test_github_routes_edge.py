"""Regression tests for GitHub integration edge cases (Task 5).

Covers: missing response fields, null repository metadata, invalid tokens (401),
GitHub API 403 rate limits (403), successful connection, repository listing,
test connection, and that tokens are never exposed in API responses.
"""
from unittest.mock import patch

import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import User
from utils.encryption import encrypt_token
from services.github_service import GitHubRateLimitError


@pytest.fixture
def client_and_headers():
    app = create_app(testing=True)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    with app.app_context():
        db.create_all()
        dev = User(name="Dev", email="dev@example.com", username="edge_dev", role="developer")
        dev.set_password("StrongPass123")
        dev.github_token = encrypt_token("ghp_user_token_secret")
        dev.github_username = "edge_dev"
        db.session.add(dev)
        db.session.commit()
        token = create_access_token(identity="edge_dev", additional_claims={"role": "developer"})
        yield app.test_client(), {"Authorization": f"Bearer {token}"}
        db.session.remove()
        db.drop_all()


REPO_FULL = {
    "id": 1, "name": "repo", "full_name": "owner/repo",
    "owner": {"login": "owner"}, "description": "desc",
    "html_url": "https://github.com/owner/repo", "clone_url": "https://github.com/owner/repo.git",
    "default_branch": "main", "private": False, "language": "Python",
    "stargazers_count": 5, "forks_count": 2, "topics": ["ci"], "updated_at": "2026-01-01T00:00:00Z",
}


def test_list_repos_normalizes_missing_fields(client_and_headers):
    client, headers = client_and_headers
    # Missing id/name/full_name/html_url and null owner/description/stars
    sparse = {
        "id": None, "name": None, "full_name": None, "owner": None,
        "description": None, "html_url": None, "private": None,
        "language": None, "stargazers_count": None, "forks_count": None,
    }
    with patch("services.github_service.GitHubService.get_repos", return_value=[sparse]):
        res = client.get("/api/v1/github/repos", headers=headers)
    assert res.status_code == 200
    data = res.get_json()
    assert isinstance(data, list) and len(data) == 1
    repo = data[0]
    # No 500; fields coalesced to safe defaults
    assert repo["name"] == ""
    assert repo["owner"] == ""
    assert repo["stars"] == 0
    assert repo["forks"] == 0
    assert repo["visibility"] in ("public", "private")


def test_list_repos_handles_null_metadata(client_and_headers):
    client, headers = client_and_headers
    null_meta = dict(REPO_FULL, description=None, language=None, stargazers_count=None, forks_count=None, topics=None)
    with patch("services.github_service.GitHubService.get_repos", return_value=[null_meta]):
        res = client.get("/api/v1/github/repos", headers=headers)
    assert res.status_code == 200
    repo = res.get_json()[0]
    assert repo["description"] is None
    assert repo["stars"] == 0
    assert repo["forks"] == 0
    assert repo["topics"] == []


def test_list_repos_skips_malformed_entries(client_and_headers):
    client, headers = client_and_headers
    with patch("services.github_service.GitHubService.get_repos", return_value=[REPO_FULL, "not-a-dict", None]):
        res = client.get("/api/v1/github/repos", headers=headers)
    assert res.status_code == 200
    assert len(res.get_json()) == 1


def test_invalid_token_returns_401(client_and_headers):
    client, headers = client_and_headers
    with patch("services.github_service.GitHubService.get_repos", side_effect=PermissionError("GitHub token is invalid or expired")):
        res = client.get("/api/v1/github/repos", headers=headers)
    assert res.status_code == 401
    assert res.get_json()["error_code"] == "GITHUB_TOKEN_INVALID"


def test_rate_limit_returns_403_not_401(client_and_headers):
    client, headers = client_and_headers
    with patch("services.github_service.GitHubService.get_repos",
               side_effect=GitHubRateLimitError("GitHub API rate limit exceeded")):
        res = client.get("/api/v1/github/repos", headers=headers)
    assert res.status_code == 403
    assert res.get_json()["error_code"] == "GITHUB_RATE_LIMIT"


def test_test_connection_success_does_not_return_token(client_and_headers):
    client, headers = client_and_headers
    with patch("services.github_service.GitHubService.get_user",
               return_value={"login": "octocat", "id": 1, "avatar_url": "https://avatars.example/octocat"}):
        res = client.post("/api/v1/github/test", json={"token": "ghp_secret_should_not_leak"}, headers=headers)
    assert res.status_code == 200
    body = res.get_data(as_text=True)
    assert "ghp_secret_should_not_leak" not in body
    assert res.get_json()["github_username"] == "octocat"


def test_test_connection_invalid_token_returns_401(client_and_headers):
    client, headers = client_and_headers
    with patch("services.github_service.GitHubService.get_user", side_effect=PermissionError("GitHub token is invalid or expired")):
        res = client.post("/api/v1/github/test", json={"token": "ghp_bad"}, headers=headers)
    assert res.status_code == 401
    assert res.get_json()["error_code"] == "GITHUB_TOKEN_INVALID"


def test_test_connection_rate_limit_returns_403(client_and_headers):
    client, headers = client_and_headers
    with patch("services.github_service.GitHubService.get_user",
               side_effect=GitHubRateLimitError("rate limited")):
        res = client.post("/api/v1/github/test", json={"token": "ghp_x"}, headers=headers)
    assert res.status_code == 403
    assert res.get_json()["error_code"] == "GITHUB_RATE_LIMIT"


def test_connect_success_does_not_return_token(client_and_headers):
    client, headers = client_and_headers
    with patch("services.github_service.GitHubService.get_user",
               return_value={"login": "octocat", "id": 1, "avatar_url": "https://avatars.example/octocat"}):
        res = client.post("/api/v1/github/connect", json={"token": "ghp_connect_secret"}, headers=headers)
    assert res.status_code == 200
    body = res.get_data(as_text=True)
    assert "ghp_connect_secret" not in body
    assert res.get_json()["github_username"] == "octocat"
    # Token should be stored encrypted, not plaintext
    from models import User as U
    user = U.query.filter_by(username="edge_dev").first()
    assert user.github_token != "ghp_connect_secret"
    assert user.github_token.startswith("gAAAAA") or len(user.github_token) > 20


def test_connect_requires_token(client_and_headers):
    client, headers = client_and_headers
    res = client.post("/api/v1/github/connect", json={}, headers=headers)
    assert res.status_code == 400


def test_status_does_not_leak_token(client_and_headers):
    client, headers = client_and_headers
    res = client.get("/api/v1/github/status", headers=headers)
    assert res.status_code == 200
    body = res.get_data(as_text=True)
    assert "ghp_user_token_secret" not in body
    assert res.get_json()["connected"] is True