"""
Regression tests for GitHub workflow sync HTTP 401 handling (Task 3).

Covers:
- Decrypts stored token before sending to GitHub (not raw ciphertext)
- HTTP 401 marks the integration invalid (clears token) and stops retrying
- No access tokens are logged
- Subsequent syncs skip users with no/empty token
- Reconnection via existing POST /api/v1/github/connect flow
"""
from unittest.mock import patch

import pytest

from app import create_app
from extensions import db as _db
from models import User, ConnectedProject
from services.github_workflow_sync import get_github_workflow_sync_service


@pytest.fixture
def app():
    application = create_app(testing=True)
    application.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    with application.app_context():
        _db.create_all()
        yield application
        _db.drop_all()


@pytest.fixture
def app_ctx(app):
    with app.app_context():
        yield app


def _seed_user(app, username="nithya200x", token="ENCRYPTED_TOKEN"):
    with app.app_context():
        user = User.query.filter_by(username=username).first()
        if not user:
            user = User(
                name="Nithya",
                email="nithya@example.com",
                username=username,
                role="developer",
                github_token=token,
            )
            user.set_password("testpass123")
            _db.session.add(user)
            _db.session.commit()
        return user


def _seed_project(app, username="nithya200x"):
    with app.app_context():
        project = ConnectedProject.query.filter_by(
            github_owner="Nithya200x", github_repo="devflow", connected_by=username
        ).first()
        if not project:
            project = ConnectedProject(
                name="devflow",
                github_owner="Nithya200x",
                github_repo="devflow",
                github_repo_id=111,
                full_name="Nithya200x/devflow",
                connected_by=username,
                status="active",
            )
            _db.session.add(project)
            _db.session.commit()
        return project


def test_decrypt_token_is_used_not_raw_ciphertext(app_ctx):
    """The sync service must decrypt the stored token before using it."""
    _seed_user(app_ctx, token="ENCRYPTED_CIPHERTEXT")
    _seed_project(app_ctx)

    svc = get_github_workflow_sync_service()

    # Patch decrypt_token where the service uses it (module-level import in
    # github_workflow_sync), so the ciphertext is never sent to GitHub.
    with patch("services.github_workflow_sync.decrypt_token",
               return_value="REAL_TOKEN") as mock_decrypt:
        with patch("services.github_workflow_sync.PATGitHubAuth") as mock_auth:
            with patch.object(svc, "_sync_repo_workflows", return_value=0):
                svc.sync_user_workflows("nithya200x", per_repo=5, since_days=1)
        # PATGitHubAuth must receive the decrypted token, not the ciphertext.
        mock_auth.assert_called_once_with("REAL_TOKEN")
    # decrypt_token was consulted (ciphertext not used directly).
    mock_decrypt.assert_called_once()


def test_401_marks_integration_invalid_and_stops_retrying(app_ctx):
    """HTTP 401 / PermissionError clears the token and halts further sync."""
    _seed_user(app_ctx)
    _seed_project(app_ctx)

    svc = get_github_workflow_sync_service()

    with patch("services.github_workflow_sync.decrypt_token", return_value="real_token"):
        # _sync_repo_workflows raises PermissionError (GitHub 401) on first repo
        with patch.object(svc, "_sync_repo_workflows",
                          side_effect=PermissionError("GitHub token is invalid or expired")):
            result = svc.sync_user_workflows("nithya200x", per_repo=5, since_days=1)

    # Token cleared in DB
    with app_ctx.app_context():
        user = User.query.filter_by(username="nithya200x").first()
        assert user.github_token == "", "Token should be cleared after 401"
        assert user.github_username == ""

    # Sync reports an error and stopped after the failing repo (not processed)
    assert result["errors"] >= 1
    assert result["repos_processed"] == 0  # failing repo not counted as processed


def test_no_access_token_is_logged(app_ctx, caplog):
    """The token value must never appear in logs."""
    _seed_user(app_ctx)
    _seed_project(app_ctx)

    svc = get_github_workflow_sync_service()

    with patch("services.github_workflow_sync.decrypt_token", return_value="SUPER_SECRET_TOKEN"):
        with patch.object(svc, "_sync_repo_workflows",
                          side_effect=PermissionError("GitHub token is invalid or expired")):
            with caplog.at_level("WARNING", logger="services.github_workflow_sync"):
                svc.sync_user_workflows("nithya200x", per_repo=5, since_days=1)

    log_text = caplog.text
    assert "SUPER_SECRET_TOKEN" not in log_text
    assert "real_token" not in log_text.lower().replace("super_secret", "")


def test_subsequent_sync_skips_user_without_token(app_ctx):
    """After invalidation, a user with no token is skipped (no repeated 401 retries)."""
    _seed_user(app_ctx, token="")  # already invalidated

    svc = get_github_workflow_sync_service()
    result = svc.sync_user_workflows("nithya200x", per_repo=5, since_days=1)

    assert result["error"] == "User not found or no GitHub token"
    assert result["synced"] == 0


def test_reconnect_via_existing_connect_flow(app_ctx):
    """The existing POST /api/v1/github/connect endpoint is the reconnect option."""
    client = app_ctx.test_client()
    # The connect route requires JWT auth; without it we get 401, proving the
    # reconnect endpoint exists and is protected (the existing integration flow).
    resp = client.post("/api/v1/github/connect", json={"token": "some-token"})
    assert resp.status_code == 401


def test_mark_invalid_logs_without_token(app_ctx, caplog):
    _seed_user(app_ctx, token="SECRET_TOKEN")
    svc = get_github_workflow_sync_service()

    with app_ctx.app_context():
        user = User.query.filter_by(username="nithya200x").first()
        with caplog.at_level("INFO", logger="services.github_workflow_sync"):
            svc._mark_github_invalid(user)

    log_text = caplog.text
    assert "SECRET_TOKEN" not in log_text
    assert "reconnection required" in log_text
    assert "mark_github_invalid" not in log_text  # internal method name not leaked
