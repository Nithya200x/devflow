"""Regression tests for:
1. GitHub workflow-sync worker session lifecycle (no detached ORM objects,
   serialize before closing the session, no leaked/aborted sessions).
2. Transaction rollback: a failed SQLAlchemy query must not leave a reused
   session in an aborted transaction (extensions.retry_on_db_disconnect).
"""
import pytest
from datetime import datetime, timezone
from sqlalchemy import text

from app import create_app
from extensions import db, retry_on_db_disconnect
from models import User, ConnectedProject, GitHubWorkflowRun
from services.github_workflow_sync import get_github_workflow_sync_service


@pytest.fixture
def app_ctx():
    app = create_app(testing=True)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    with app.app_context():
        db.create_all()
        user = User(name="Bob", email="bob@example.com", username="bob", role="developer",
                    github_token="ENC_TOKEN")
        user.set_password("pass")
        db.session.add(user)
        project = ConnectedProject(name="demo", github_owner="bob", github_repo="demo",
                                  github_repo_id=1, full_name="bob/demo",
                                  connected_by="bob", status="active")
        db.session.add(project)
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


def _now():
        return datetime.now(timezone.utc)


def _seed_run(owner="bob", repo="demo", run_id=5001):
    r = GitHubWorkflowRun(
        run_id=run_id, run_number=1, run_attempt=1, repo_owner=owner, repo_name=repo,
        repo_full_name=f"{owner}/{repo}", workflow_name="CI", workflow_id=7,
        commit_sha="abc", branch="main", status="completed", conclusion="success",
        actor_login="bob", created_at=_now(), updated_at=_now(),
        html_url="",
        provider="github_actions", synced_by=owner,
    )
    db.session.add(r)
    db.session.commit()


def _mk_user(username, email):
    u = User(name=username, email=email, username=username, role="developer")
    u.set_password("pass")
    return u


def test_get_workflow_runs_serializes_before_closing_session(app_ctx):
    """get_workflow_runs must not access ORM objects after _close_session().

    Before the fix, the session was removed and then _run_to_dict(r) was called
    on detached instances, raising 'not bound to a Session'.
    """
    _seed_run()
    svc = get_github_workflow_sync_service()
    result = svc.get_workflow_runs("bob")
    assert result["total"] == 1
    assert len(result["runs"]) == 1
    assert result["runs"][0]["run_id"] == 5001
    assert result["runs"][0]["repo_full_name"] == "bob/demo"


def test_sync_then_fresh_query_after_close_is_usable(app_ctx):
    """After sync_user_workflows closes the session, a fresh query still works
    (no leaked session / no data loss) and the user remains queryable."""
    _seed_run()
    svc = get_github_workflow_sync_service()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("services.github_workflow_sync.decrypt_token", lambda t: "real_token")
        # Mock the GitHub API call so no network is needed; syncing persists the run.
        with pytest.MonkeyPatch.context() as mp2:
            mp2.setattr(svc, "_sync_repo_workflows", lambda *a, **k: 0)
            svc.sync_user_workflows("bob", per_repo=5, since_days=1)
    # Session was closed/removed by the service; a fresh query must still work.
    user = User.query.filter_by(username="bob").first()
    assert user is not None
    assert user.github_token == "ENC_TOKEN"


def test_close_session_rolls_back_uncommitted_and_leaves_session_usable(app_ctx):
    """_close_session must roll back before remove so a reused session is not
    left in an aborted transaction."""
    svc = get_github_workflow_sync_service()
    # Start an uncommitted transaction
    db.session.add(_mk_user("tmp", "tmp@example.com"))
    db.session.flush()
    assert User.query.filter_by(username="tmp").first() is not None  # visible in txn
    svc._close_session()
    # After close, session is usable (not aborted) and the uncommitted row is gone (rolled back)
    assert User.query.filter_by(username="tmp").first() is None
    # And we can still write
    db.session.add(_mk_user("ok", "ok@example.com"))
    db.session.commit()
    assert User.query.filter_by(username="ok").first() is not None


@retry_on_db_disconnect()
def _boom():
    # Deterministic SQLAlchemyError (ProgrammingError) via a missing table.
    db.session.execute(text("SELECT * FROM definitely_missing_table_xyz"))
    return "should not reach"


def test_retry_decorator_rolls_back_on_sqlalchemy_error(app_ctx):
    """A failed query through the decorator must roll back the session so it is
    not left aborted and reuse is safe."""
    with pytest.raises(Exception):
        _boom()
    # Session must be usable again (rolled back), not aborted:
    count = db.session.execute(text("SELECT COUNT(*) FROM user")).scalar()
    assert isinstance(count, int)
    # And a write still works
    db.session.add(_mk_user("after", "after@example.com"))
    db.session.commit()
    assert User.query.filter_by(username="after").first() is not None