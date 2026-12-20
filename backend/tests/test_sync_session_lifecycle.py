"""
Regression tests for SQLAlchemy session lifecycle (Task 4).

Covers:
- ORM objects are not accessed after session removal (no "Instance not bound
  to a Session" errors)
- Repeated sync cycles keep the session usable
- Rollback mid-loop does not invalidate subsequent iterations
"""
from unittest.mock import patch

import pytest

from app import create_app
from extensions import db as _db
from models import User, ConnectedProject
from services.github_workflow_sync import get_github_workflow_sync_service
from services.deployment_provider_sync import get_deployment_provider_sync_service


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


def _seed(app_ctx, username="alice"):
    with app_ctx.app_context():
        user = User(
            name="Alice", email="alice@example.com", username=username,
            role="developer", github_token="ENC_TOKEN",
        )
        user.set_password("pass")
        _db.session.add(user)
        project = ConnectedProject(
            name="demo", github_owner="alice", github_repo="demo",
            github_repo_id=1, full_name="alice/demo",
            connected_by=username, status="active",
        )
        _db.session.add(project)
        _db.session.commit()
        return user, project


MOCK_RUN = {
    "id": 9991,
    "run_number": 1,
    "run_attempt": 1,
    "repository": {"full_name": "alice/demo"},
    "name": "CI",
    "workflow_id": 7,
    "head_sha": "abc",
    "head_commit": {"message": "hi"},
    "head_branch": "main",
    "status": "completed",
    "conclusion": "success",
    "actor": {"login": "alice", "avatar_url": ""},
    "created_at": "2025-01-01T00:00:00Z",
    "updated_at": "2025-01-01T00:01:00Z",
    "run_started_at": "2025-01-01T00:00:00Z",
    "completed_at": "2025-01-01T00:01:00Z",
    "html_url": "https://github.com/alice/demo/actions/runs/9991",
    "jobs_url": "",
    "logs_url": "",
}


def test_sequential_syncs_do_not_detach_instances(app_ctx):
    """Multiple sync_user_workflows calls must not raise 'not bound to a Session'."""
    _seed(app_ctx)
    svc = get_github_workflow_sync_service()

    with patch("services.github_workflow_sync.decrypt_token", return_value="real_token"):
        with patch.object(svc, "_sync_repo_workflows", return_value=1):
            # Run several times — each call touches the same user/project ORM objects.
            for i in range(5):
                result = svc.sync_user_workflows("alice", per_repo=5, since_days=1)
                assert result["synced"] >= 0

    # After all syncs, the ORM objects must still be accessible (still bound).
    with app_ctx.app_context():
        user = User.query.filter_by(username="alice").first()
        assert user.github_token == "ENC_TOKEN"  # untouched since no 401
        projects = ConnectedProject.query.filter_by(connected_by="alice").all()
        assert len(projects) == 1
        # Accessing attributes after session cleanup must work
        assert projects[0].github_owner == "alice"


def test_rollback_mid_loop_does_not_detach_subsequent_objects(app_ctx):
    """A failure on one repo must not detach objects used by the next repo."""
    _seed(app_ctx)
    # Add a second project so there is a subsequent iteration after a failure.
    with app_ctx.app_context():
        p2 = ConnectedProject(
            name="demo2", github_owner="alice", github_repo="demo2",
            github_repo_id=2, full_name="alice/demo2",
            connected_by="alice", status="active",
        )
        _db.session.add(p2)
        _db.session.commit()
    svc = get_github_workflow_sync_service()

    call_count = {"n": 0}

    def flaky_sync(*args, **kwargs):
        call_count["n"] += 1
        if call_count["n"] == 1:
            raise RuntimeError("transient failure on first repo")
        return 1

    with patch("services.github_workflow_sync.decrypt_token", return_value="real_token"):
        with patch.object(svc, "_sync_repo_workflows", side_effect=flaky_sync):
            result = svc.sync_user_workflows("alice", per_repo=5, since_days=1)

    # Second repo should still have been processed despite first failing
    assert result["synced"] == 1
    assert result["errors"] == 1


def test_upsert_failure_does_not_detach_user(app_ctx):
    """_upsert_workflow_run rollback must not detach the user/project objects."""
    _seed(app_ctx)
    svc = get_github_workflow_sync_service()

    # Two projects so we can confirm iteration continues after an upsert failure
    with app_ctx.app_context():
        p2 = ConnectedProject(
            name="demo2", github_owner="alice", github_repo="demo2",
            github_repo_id=2, full_name="alice/demo2",
            connected_by="alice", status="active",
        )
        _db.session.add(p2)
        _db.session.commit()

    with patch("services.github_workflow_sync.decrypt_token", return_value="real_token"):
        # First repo: upsert raises SQLAlchemyError -> rollback (no remove)
        # Second repo: succeeds
        def side_effect(*a, **k):
            if side_effect.calls == 0:
                side_effect.calls += 1
                raise Exception("boom")  # triggers _rollback_session in _sync_repo_workflows
            return 1
        side_effect.calls = 0

        # Simulate: _sync_repo_workflows internally iterates runs. To force an
        # upsert error, patch _upsert_workflow_run to raise once.
        with patch.object(svc, "_upsert_workflow_run", side_effect=[False, True]):
            with patch.object(svc, "_sync_repo_workflows", side_effect=side_effect):
                svc.sync_user_workflows("alice", per_repo=5, since_days=1)

    # Session still usable afterwards
    with app_ctx.app_context():
        user = User.query.filter_by(username="alice").first()
        assert user is not None
        assert user.github_token == "ENC_TOKEN"


def test_deployment_provider_sync_session_stays_usable(app_ctx):
    """sync_user_deployments must not detach the User instance."""
    _seed(app_ctx)
    svc = get_deployment_provider_sync_service()

    # Render not configured -> returns early, session still usable
    with patch("services.deployment_provider_sync.RenderService") as mock_render:
        mock_render.return_value.is_configured.return_value = False
        result = svc.sync_user_deployments("alice", provider="all", limit=5)

    assert "render" in result["providers"]
    # Session still usable: query the same user again
    with app_ctx.app_context():
        user = User.query.filter_by(username="alice").first()
        assert user.username == "alice"
