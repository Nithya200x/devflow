import pytest
import json
from unittest.mock import MagicMock, patch
from services.deployment_service import DeploymentService, DeploymentServiceError
from app import create_app
from extensions import db as _db


@pytest.fixture
def app():
    application = create_app(testing=True)
    application.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    with application.app_context():
        _db.create_all()
        yield application
        _db.drop_all()


def make_mock_deployment(**kwargs):
    d = MagicMock()
    d.id = kwargs.get("id", 1)
    d.deployment_id = kwargs.get("deployment_id", "dep_test")
    d.project_id = kwargs.get("project_id", 1)
    d.repository = kwargs.get("repository", "owner/repo")
    d.commit_sha = kwargs.get("commit_sha", "abc123")
    d.branch = kwargs.get("branch", "main")
    d.environment = kwargs.get("environment", "dev")
    d.status = kwargs.get("status", "building")
    d.workflow_run_id = kwargs.get("workflow_run_id", None)
    d.started_at = kwargs.get("started_at", None)
    d.completed_at = kwargs.get("completed_at", None)
    d.triggered_by = kwargs.get("triggered_by", "user1")
    d.rollback_available = kwargs.get("rollback_available", False)
    d.logs_json = kwargs.get("logs_json", "{}")
    d.deployed_by = kwargs.get("deployed_by", "user1")
    d.created_at = kwargs.get("created_at", None)
    return d


class TestDeploymentToDict:
    def test_returns_all_fields(self):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        d = make_mock_deployment(
            deployment_id="dep_dict", repository="owner/repo",
            commit_sha="abc123", branch="main", environment="prod",
            status="running", workflow_run_id=42, started_at=now,
            completed_at=None, triggered_by="user1", rollback_available=False,
            logs_json='{"key": "val"}', deployed_by="user1", created_at=now,
        )
        result = DeploymentService._deployment_to_dict(d)
        assert result["deployment_id"] == "dep_dict"
        assert result["repository"] == "owner/repo"
        assert result["commit_sha"] == "abc123"
        assert result["branch"] == "main"
        assert result["environment"] == "prod"
        assert result["status"] == "running"
        assert result["workflow_run_id"] == 42
        assert result["started_at"] is not None
        assert result["completed_at"] is None
        assert result["triggered_by"] == "user1"
        assert result["rollback_available"] is False
        assert result["logs_json"] == '{"key": "val"}'
        assert result["deployed_by"] == "user1"
        assert result["id"] == 1
        assert result["project_id"] == 1


class TestUpdateStatus:
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.db")
    def test_updates_status(self, mock_db, mock_deployment_cls):
        mock_filter = MagicMock()
        mock_filter.first.return_value = make_mock_deployment(
            deployment_id="dep1", status="queued"
        )
        mock_deployment_cls.query.filter_by.return_value = mock_filter

        result = DeploymentService.update_status("dep1", "building")
        assert result["status"] == "building"

    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.db")
    def test_sets_completed_at_on_terminal_status(self, mock_db, mock_deployment_cls):
        mock_filter = MagicMock()
        mock_filter.first.return_value = make_mock_deployment(
            deployment_id="dep1", status="building"
        )
        mock_deployment_cls.query.filter_by.return_value = mock_filter

        result = DeploymentService.update_status("dep1", "success")
        assert result["status"] == "success"
        assert result["completed_at"] is not None

    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.db")
    def test_sets_rollback_available_on_success(self, mock_db, mock_deployment_cls):
        mock_filter = MagicMock()
        mock_filter.first.return_value = make_mock_deployment(
            deployment_id="dep1", status="building"
        )
        mock_deployment_cls.query.filter_by.return_value = mock_filter

        result = DeploymentService.update_status("dep1", "success")
        assert result["rollback_available"] is True

    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.db")
    def test_raises_on_invalid_status(self, mock_db, mock_deployment_cls):
        mock_filter = MagicMock()
        mock_filter.first.return_value = make_mock_deployment(
            deployment_id="dep1", status="queued"
        )
        mock_deployment_cls.query.filter_by.return_value = mock_filter

        with pytest.raises(DeploymentServiceError, match="Invalid status"):
            DeploymentService.update_status("dep1", "invalid_status")

    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.db")
    def test_updates_workflow_run_id(self, mock_db, mock_deployment_cls):
        mock_filter = MagicMock()
        mock_filter.first.return_value = make_mock_deployment(
            deployment_id="dep1", status="building"
        )
        mock_deployment_cls.query.filter_by.return_value = mock_filter

        result = DeploymentService.update_status("dep1", "success", workflow_run_id=42)
        assert result["workflow_run_id"] == 42

    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.db")
    def test_updates_logs(self, mock_db, mock_deployment_cls):
        mock_filter = MagicMock()
        mock_filter.first.return_value = make_mock_deployment(
            deployment_id="dep1", status="building", logs_json="{}"
        )
        mock_deployment_cls.query.filter_by.return_value = mock_filter

        result = DeploymentService.update_status("dep1", "success", logs={"build_url": "https://..."})
        assert "build_url" in json.loads(result["logs_json"])


class TestGetAll:
    @patch("services.deployment_service.Deployment")
    def test_returns_all_deployments_descending(self, mock_deployment_cls):
        mock_deployment_cls.query.order_by.return_value.all.return_value = [
            make_mock_deployment(id=2, deployment_id="dep2"),
            make_mock_deployment(id=1, deployment_id="dep1"),
        ]
        deps = DeploymentService.get_all()
        assert len(deps) == 2
        assert deps[0]["deployment_id"] == "dep2"

    @patch("services.deployment_service.Deployment")
    def test_filters_by_project_id(self, mock_deployment_cls):
        mock_deployment_cls.query.filter_by.return_value.order_by.return_value.all.return_value = [
            make_mock_deployment(project_id=1, deployment_id="dep1"),
        ]
        deps = DeploymentService.get_all(project_id=1)
        assert len(deps) == 1
        assert deps[0]["project_id"] == 1

    @patch("services.deployment_service.Deployment")
    def test_returns_empty_when_no_deployments(self, mock_deployment_cls):
        mock_deployment_cls.query.order_by.return_value.all.return_value = []
        deps = DeploymentService.get_all()
        assert deps == []


class TestTriggerDeployment:
    @patch("services.deployment_service.User")
    @patch("services.deployment_service.DeploymentService._get_gh_actions")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    def test_creates_deployment_and_triggers_workflow(
        self, mock_project_cls, mock_deployment_cls, mock_db, mock_get_gh, mock_user_cls,
    ):
        mock_project = MagicMock()
        mock_project.id = 1
        mock_project.github_owner = "owner"
        mock_project.github_repo = "repo"
        mock_project.full_name = "owner/repo"
        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = MagicMock()
        mock_user_cls.query.filter_by.return_value = mock_user_filter

        mock_gh = MagicMock()
        mock_get_gh.return_value = mock_gh

        def _make_deployment(**kwargs):
            return make_mock_deployment(**kwargs)

        mock_deployment_cls.side_effect = _make_deployment

        result = DeploymentService.trigger_deployment(
            project_id=1, branch="main", commit_sha="abc123",
            environment="dev", triggered_by="testuser",
        )

        assert result["branch"] == "main"
        assert result["commit_sha"] == "abc123"
        assert result["environment"] == "dev"
        assert result["repository"] == "owner/repo"
        assert result["triggered_by"] == "testuser"
        assert result["project_id"] == 1

        mock_gh.trigger_workflow_dispatch.assert_called_once_with(
            owner="owner", repo="repo", workflow_id="deploy.yml",
            ref="main", inputs={"environment": "dev", "commit_sha": "abc123"},
        )

    @patch("services.deployment_service.User")
    @patch("services.deployment_service.DeploymentService._get_gh_actions")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    def test_sets_failed_status_on_workflow_error(
        self, mock_project_cls, mock_deployment_cls, mock_db, mock_get_gh, mock_user_cls,
    ):
        mock_project = MagicMock()
        mock_project.id = 2
        mock_project.github_owner = "owner"
        mock_project.github_repo = "repo"
        mock_project.full_name = "owner/repo"
        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = MagicMock()
        mock_user_cls.query.filter_by.return_value = mock_user_filter

        mock_gh = MagicMock()
        mock_gh.trigger_workflow_dispatch.side_effect = Exception("API error")
        mock_get_gh.return_value = mock_gh

        with pytest.raises(DeploymentServiceError, match="Failed to trigger deployment"):
            DeploymentService.trigger_deployment(
                project_id=2, branch="main", commit_sha="abc",
                environment="dev", triggered_by="testuser",
            )

    @patch("services.deployment_service.User")
    @patch("services.deployment_service.DeploymentService._get_gh_actions")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    def test_resolves_empty_commit_via_github_api(
        self, mock_project_cls, mock_deployment_cls, mock_db, mock_get_gh, mock_user_cls,
    ):
        mock_project = MagicMock()
        mock_project.id = 1
        mock_project.github_owner = "owner"
        mock_project.github_repo = "repo"
        mock_project.full_name = "owner/repo"
        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = MagicMock()
        mock_user_cls.query.filter_by.return_value = mock_user_filter

        mock_gh = MagicMock()
        mock_gh.get_commit_sha.return_value = "resolved_sha_abc123"
        mock_get_gh.return_value = mock_gh

        def _make_deployment(**kwargs):
            return make_mock_deployment(**kwargs)

        mock_deployment_cls.side_effect = _make_deployment

        result = DeploymentService.trigger_deployment(
            project_id=1, branch="main", commit_sha="",
            environment="dev", triggered_by="testuser",
        )

        assert result["commit_sha"] == "resolved_sha_abc123"
        mock_gh.get_commit_sha.assert_called_once_with("owner", "repo", "main")
        mock_gh.trigger_workflow_dispatch.assert_called_once_with(
            owner="owner", repo="repo", workflow_id="deploy.yml",
            ref="main", inputs={"environment": "dev", "commit_sha": "resolved_sha_abc123"},
        )

    @patch("services.deployment_service.ConnectedProject")
    def test_raises_when_project_not_found(self, mock_project_cls):
        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = None
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        with pytest.raises(DeploymentServiceError, match="Project not found"):
            DeploymentService.trigger_deployment(
                project_id=999, branch="main", commit_sha="abc",
                environment="dev", triggered_by="testuser",
            )


class TestRollbackDeployment:
    @patch("services.deployment_service.DeploymentService._get_k8s")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    def test_creates_rollback_deployment(
        self, mock_project_cls, mock_deployment_cls, mock_db, mock_get_k8s,
    ):
        mock_project = MagicMock()
        mock_project.id = 3
        mock_project.repository = "owner/repo"
        mock_project.commit_sha = "abc123"
        mock_project.branch = "main"
        mock_project.environment = "dev"
        mock_project.kubernetes_namespace = "devflow"
        mock_project.kubernetes_deployment = "backend"
        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_dep = make_mock_deployment(
            id=1, deployment_id="dep_orig", project_id=3,
            status="success", commit_sha="abc123", branch="main", environment="dev",
        )
        mock_deployment_cls.query.get_or_404.return_value = mock_dep

        mock_k8s = MagicMock()
        mock_get_k8s.return_value = mock_k8s
        mock_k8s.get_deployment.return_value = {
            "containers": [{"name": "backend", "image": "devflow-backend:latest"}],
        }
        mock_k8s.patch_deployment.return_value = {"success": True}

        def make_deployment(**kwargs):
            d = make_mock_deployment(**kwargs)
            return d

        mock_deployment_cls.side_effect = make_deployment

        result = DeploymentService.rollback_deployment(1, "testuser")
        assert result["triggered_by"] == "testuser"
        mock_k8s.patch_deployment.assert_called_once()

    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    def test_raises_when_no_k8s_configured(self, mock_project_cls, mock_deployment_cls):
        mock_project = MagicMock()
        mock_project.id = 4
        mock_project.kubernetes_namespace = ""
        mock_project.kubernetes_deployment = ""
        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_dep = make_mock_deployment(id=2, deployment_id="dep_nok8s", project_id=4)
        mock_deployment_cls.query.get_or_404.return_value = mock_dep

        with pytest.raises(DeploymentServiceError, match="Project has no Kubernetes deployment configured"):
            DeploymentService.rollback_deployment(2, "testuser")


class TestGetRolloutStatus:
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    @patch("services.deployment_service.KubernetesService")
    def test_returns_rollout_status(
        self, mock_k8s_cls, mock_project_cls, mock_deployment_cls,
    ):
        mock_project = MagicMock()
        mock_project.id = 5
        mock_project.kubernetes_namespace = "devflow"
        mock_project.kubernetes_deployment = "backend"
        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_dep = make_mock_deployment(id=3, deployment_id="dep_rollout", project_id=5)
        mock_deployment_cls.query.get_or_404.return_value = mock_dep

        mock_k8s = MagicMock()
        mock_k8s_cls.return_value = mock_k8s
        mock_k8s.get_rollout_status.return_value = {
            "deployment": "backend", "namespace": "devflow",
            "desired_replicas": 3, "available_replicas": 3, "status": "complete",
        }

        result = DeploymentService.get_rollout_status(3)
        assert result["status"] == "complete"
        assert result["available_replicas"] == 3

    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    def test_returns_not_configured_when_no_k8s(self, mock_project_cls, mock_deployment_cls):
        mock_project = MagicMock()
        mock_project.id = 6
        mock_project.kubernetes_namespace = ""
        mock_project.kubernetes_deployment = ""
        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_dep = make_mock_deployment(id=4, deployment_id="dep_nok8s2", project_id=6)
        mock_deployment_cls.query.get_or_404.return_value = mock_dep

        result = DeploymentService.get_rollout_status(4)
        assert result["status"] == "not_configured"


class TestReconcileStaleDeployments:
    @pytest.fixture
    def mock_user(self):
        user = MagicMock()
        user.github_token = "encrypted_token"
        return user

    @pytest.fixture
    def mock_project(self):
        project = MagicMock()
        project.id = 1
        project.github_owner = "owner"
        project.github_repo = "repo"
        project.full_name = "owner/repo"
        return project

    def make_mock_dep(self, deployment_id="dep1", status="building", workflow_run_id=None, 
                      started_at=None, project_id=1):
        from datetime import datetime, timedelta, timezone
        if started_at is None:
            started_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        d = MagicMock()
        d.id = 1
        d.deployment_id = deployment_id
        d.project_id = project_id
        d.repository = "owner/repo"
        d.commit_sha = "abc123"
        d.branch = "main"
        d.environment = "dev"
        d.status = status
        d.workflow_run_id = workflow_run_id
        d.started_at = started_at
        d.completed_at = None
        d.triggered_by = "user1"
        d.rollback_available = False
        d.logs_json = "{}"
        d.deployed_by = "user1"
        d.created_at = started_at
        return d

    @patch("services.deployment_service.User")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    @patch("services.deployment_service.decrypt_token")
    @patch("services.deployment_service.GitHubActionsService")
    def test_reconcile_success_run(self, mock_gh_cls, mock_decrypt, mock_project_cls, 
                                   mock_deployment_cls, mock_db, mock_user_cls, mock_user, mock_project):
        """Test reconciliation updates deployment to success when GitHub run succeeded."""
        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = mock_user
        mock_user_cls.query.filter_by.return_value = mock_user_filter
        mock_decrypt.return_value = "decrypted_token"

        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_dep = self.make_mock_dep(deployment_id="dep_success", status="building", workflow_run_id=12345)
        mock_deployment_cls.query.filter.return_value.all.return_value = [mock_dep]

        mock_gh = MagicMock()
        mock_gh_cls.return_value = mock_gh
        mock_gh._get.return_value = {
            "id": 12345,
            "name": "Deploy",
            "workflow_id": 42,
            "head_branch": "main",
            "head_sha": "abc123",
            "status": "completed",
            "conclusion": "success",
            "display_title": "Deploy to dev",
            "actor": {"login": "user1", "avatar_url": ""},
            "triggering_actor": {"login": "user1", "avatar_url": ""},
            "event": "workflow_dispatch",
            "run_started_at": "2025-01-01T00:00:00Z",
            "created_at": "2025-01-01T00:00:00Z",
            "updated_at": "2025-01-01T00:05:00Z",
            "html_url": "https://github.com/owner/repo/actions/runs/12345",
            "logs_url": "https://api.github.com/repos/owner/repo/actions/runs/12345/logs",
            "jobs_url": "https://api.github.com/repos/owner/repo/actions/runs/12345/jobs",
        }
        mock_gh.get_workflow_jobs.return_value = [
            {"id": 1, "name": "deploy", "status": "completed", "conclusion": "success",
             "started_at": "2025-01-01T00:00:00Z", "completed_at": "2025-01-01T00:05:00Z",
             "duration_seconds": 300, "steps": [], "html_url": ""}
        ]

        results = DeploymentService.reconcile_stale_deployments(mock_user)

        assert results["checked"] == 1
        assert results["updated"] == 1
        assert results["failed_timeout"] == 0
        assert results["failed_poll"] == 0
        assert mock_dep.status == "success"
        assert mock_dep.completed_at is not None
        assert mock_dep.rollback_available is True

    @patch("services.deployment_service.User")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    @patch("services.deployment_service.decrypt_token")
    @patch("services.deployment_service.GitHubActionsService")
    def test_reconcile_failed_run(self, mock_gh_cls, mock_decrypt, mock_project_cls, 
                                  mock_deployment_cls, mock_db, mock_user_cls, mock_user, mock_project):
        """Test reconciliation updates deployment to failed when GitHub run failed."""
        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = mock_user
        mock_user_cls.query.filter_by.return_value = mock_user_filter
        mock_decrypt.return_value = "decrypted_token"

        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_dep = self.make_mock_dep(deployment_id="dep_failed", status="building", workflow_run_id=12346)
        mock_deployment_cls.query.filter.return_value.all.return_value = [mock_dep]

        mock_gh = MagicMock()
        mock_gh_cls.return_value = mock_gh
        mock_gh._get.return_value = {
            "id": 12346,
            "name": "Deploy",
            "workflow_id": 42,
            "head_branch": "main",
            "head_sha": "abc123",
            "status": "completed",
            "conclusion": "failure",
            "display_title": "Deploy to dev",
            "actor": {"login": "user1", "avatar_url": ""},
            "triggering_actor": {"login": "user1", "avatar_url": ""},
            "event": "workflow_dispatch",
            "run_started_at": "2025-01-01T00:00:00Z",
            "created_at": "2025-01-01T00:00:00Z",
            "updated_at": "2025-01-01T00:05:00Z",
            "html_url": "https://github.com/owner/repo/actions/runs/12346",
            "logs_url": "https://api.github.com/repos/owner/repo/actions/runs/12346/logs",
            "jobs_url": "https://api.github.com/repos/owner/repo/actions/runs/12346/jobs",
        }
        mock_gh.get_workflow_jobs.return_value = []

        results = DeploymentService.reconcile_stale_deployments(mock_user)

        assert results["checked"] == 1
        assert results["updated"] == 1
        assert mock_dep.status == "failed"
        assert mock_dep.completed_at is not None

    @patch("services.deployment_service.User")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    @patch("services.deployment_service.decrypt_token")
    @patch("services.deployment_service.GitHubActionsService")
    def test_reconcile_cancelled_run(self, mock_gh_cls, mock_decrypt, mock_project_cls, 
                                     mock_deployment_cls, mock_db, mock_user_cls, mock_user, mock_project):
        """Test reconciliation updates deployment to cancelled when GitHub run was cancelled."""
        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = mock_user
        mock_user_cls.query.filter_by.return_value = mock_user_filter
        mock_decrypt.return_value = "decrypted_token"

        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_dep = self.make_mock_dep(deployment_id="dep_cancelled", status="building", workflow_run_id=12347)
        mock_deployment_cls.query.filter.return_value.all.return_value = [mock_dep]

        mock_gh = MagicMock()
        mock_gh_cls.return_value = mock_gh
        mock_gh._get.return_value = {
            "id": 12347,
            "name": "Deploy",
            "workflow_id": 42,
            "head_branch": "main",
            "head_sha": "abc123",
            "status": "completed",
            "conclusion": "cancelled",
            "display_title": "Deploy to dev",
            "actor": {"login": "user1", "avatar_url": ""},
            "triggering_actor": {"login": "user1", "avatar_url": ""},
            "event": "workflow_dispatch",
            "run_started_at": "2025-01-01T00:00:00Z",
            "created_at": "2025-01-01T00:00:00Z",
            "updated_at": "2025-01-01T00:05:00Z",
            "html_url": "https://github.com/owner/repo/actions/runs/12347",
            "logs_url": "https://api.github.com/repos/owner/repo/actions/runs/12347/logs",
            "jobs_url": "https://api.github.com/repos/owner/repo/actions/runs/12347/jobs",
        }
        mock_gh.get_workflow_jobs.return_value = []

        results = DeploymentService.reconcile_stale_deployments(mock_user)

        assert results["checked"] == 1
        assert results["updated"] == 1
        assert mock_dep.status == "failed"  # cancelled maps to failed
        assert mock_dep.completed_at is not None

    @patch("services.deployment_service.User")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    @patch("services.deployment_service.decrypt_token")
    @patch("services.deployment_service.GitHubActionsService")
    def test_reconcile_timed_out_with_run_id(self, mock_gh_cls, mock_decrypt, mock_project_cls, 
                                             mock_deployment_cls, mock_db, mock_user_cls, mock_user, mock_project):
        """Test reconciliation marks deployment as failed when run is still running but deployment timed out."""
        from datetime import datetime, timedelta, timezone
        
        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = mock_user
        mock_user_cls.query.filter_by.return_value = mock_user_filter
        mock_decrypt.return_value = "decrypted_token"

        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        # Deployment started 20 minutes ago (past the 15 min default timeout)
        old_start = datetime.now(timezone.utc) - timedelta(minutes=20)
        mock_dep = self.make_mock_dep(deployment_id="dep_timeout", status="building", 
                                      workflow_run_id=12348, started_at=old_start)
        mock_deployment_cls.query.filter.return_value.all.return_value = [mock_dep]

        mock_gh = MagicMock()
        mock_gh_cls.return_value = mock_gh
        # Run is still in progress (not completed)
        mock_gh._get.return_value = {
            "id": 12348,
            "name": "Deploy",
            "workflow_id": 42,
            "head_branch": "main",
            "head_sha": "abc123",
            "status": "in_progress",
            "conclusion": None,
            "display_title": "Deploy to dev",
            "actor": {"login": "user1", "avatar_url": ""},
            "triggering_actor": {"login": "user1", "avatar_url": ""},
            "event": "workflow_dispatch",
            "run_started_at": "2025-01-01T00:00:00Z",
            "created_at": "2025-01-01T00:00:00Z",
            "updated_at": "2025-01-01T00:10:00Z",
            "html_url": "https://github.com/owner/repo/actions/runs/12348",
            "logs_url": "https://api.github.com/repos/owner/repo/actions/runs/12348/logs",
            "jobs_url": "https://api.github.com/repos/owner/repo/actions/runs/12348/jobs",
        }

        results = DeploymentService.reconcile_stale_deployments(mock_user)

        assert results["checked"] == 1
        assert results["updated"] == 1
        assert results["failed_timeout"] == 1
        assert mock_dep.status == "failed"
        assert mock_dep.completed_at is not None
        # Check that error mentions timeout
        logs = json.loads(mock_dep.logs_json)
        assert "timed out" in logs.get("error", "")

    @patch("services.deployment_service.User")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    @patch("services.deployment_service.decrypt_token")
    @patch("services.deployment_service.GitHubActionsService")
    def test_reconcile_run_not_found(self, mock_gh_cls, mock_decrypt, mock_project_cls, 
                                     mock_deployment_cls, mock_db, mock_user_cls, mock_user, mock_project):
        """Test reconciliation marks deployment as failed when run_id exists but run not found on GitHub."""
        from datetime import datetime, timedelta, timezone
        
        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = mock_user
        mock_user_cls.query.filter_by.return_value = mock_user_filter
        mock_decrypt.return_value = "decrypted_token"

        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        # Deployment started 20 minutes ago (past timeout) with a run_id
        old_start = datetime.now(timezone.utc) - timedelta(minutes=20)
        mock_dep = self.make_mock_dep(deployment_id="dep_run_not_found", status="building", 
                                      workflow_run_id=999999, started_at=old_start)
        mock_deployment_cls.query.filter.return_value.all.return_value = [mock_dep]

        mock_gh = MagicMock()
        mock_gh_cls.return_value = mock_gh
        # _fetch_github_run returns empty dict when run not found
        mock_gh._get.return_value = {}

        results = DeploymentService.reconcile_stale_deployments(mock_user)

        assert results["checked"] == 1
        assert results["updated"] == 1
        assert results["failed_poll"] == 1
        assert mock_dep.status == "failed"
        assert mock_dep.completed_at is not None
        logs = json.loads(mock_dep.logs_json)
        assert "not found" in logs.get("error", "")
        assert any(d.get("reason") == "run_not_found" for d in results["details"])

    @patch("services.deployment_service.User")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    @patch("services.deployment_service.decrypt_token")
    @patch("services.deployment_service.GitHubActionsService")
    def test_reconcile_no_run_id_timeout(self, mock_gh_cls, mock_decrypt, mock_project_cls, 
                                         mock_deployment_cls, mock_db, mock_user_cls, mock_user, mock_project):
        """Test reconciliation marks deployment as failed when no run_id and timed out."""
        from datetime import datetime, timedelta, timezone
        
        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = mock_user
        mock_user_cls.query.filter_by.return_value = mock_user_filter
        mock_decrypt.return_value = "decrypted_token"

        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        # Deployment started 20 minutes ago, no workflow_run_id
        old_start = datetime.now(timezone.utc) - timedelta(minutes=20)
        mock_dep = self.make_mock_dep(deployment_id="dep_no_run", status="queued", 
                                      workflow_run_id=None, started_at=old_start)
        mock_deployment_cls.query.filter.return_value.all.return_value = [mock_dep]

        results = DeploymentService.reconcile_stale_deployments(mock_user)

        assert results["checked"] == 1
        assert results["updated"] == 1
        assert results["failed_timeout"] == 1
        assert mock_dep.status == "failed"
        assert mock_dep.completed_at is not None
        logs = json.loads(mock_dep.logs_json)
        assert "timed out" in logs.get("error", "")
        assert "no workflow run ID" in logs.get("error", "")

    @patch("services.deployment_service.User")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    @patch("services.deployment_service.decrypt_token")
    @patch("services.deployment_service.GitHubActionsService")
    def test_reconcile_still_running_within_timeout(self, mock_gh_cls, mock_decrypt, mock_project_cls, 
                                                    mock_deployment_cls, mock_db, mock_user_cls, mock_user, mock_project):
        """Test reconciliation leaves deployment as-is when run is still running and within timeout."""
        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = mock_user
        mock_user_cls.query.filter_by.return_value = mock_user_filter
        mock_decrypt.return_value = "decrypted_token"

        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        # Deployment started 5 minutes ago (within 15 min timeout)
        mock_dep = self.make_mock_dep(deployment_id="dep_running", status="building", workflow_run_id=12349)
        mock_deployment_cls.query.filter.return_value.all.return_value = [mock_dep]

        mock_gh = MagicMock()
        mock_gh_cls.return_value = mock_gh
        # Run is still in progress
        mock_gh._get.return_value = {
            "id": 12349,
            "name": "Deploy",
            "workflow_id": 42,
            "head_branch": "main",
            "head_sha": "abc123",
            "status": "in_progress",
            "conclusion": None,
            "display_title": "Deploy to dev",
            "actor": {"login": "user1", "avatar_url": ""},
            "triggering_actor": {"login": "user1", "avatar_url": ""},
            "event": "workflow_dispatch",
            "run_started_at": "2025-01-01T00:00:00Z",
            "created_at": "2025-01-01T00:00:00Z",
            "updated_at": "2025-01-01T00:05:00Z",
            "html_url": "https://github.com/owner/repo/actions/runs/12349",
            "logs_url": "https://api.github.com/repos/owner/repo/actions/runs/12349/logs",
            "jobs_url": "https://api.github.com/repos/owner/repo/actions/runs/12349/jobs",
        }

        results = DeploymentService.reconcile_stale_deployments(mock_user)

        assert results["checked"] == 1
        assert results["updated"] == 0  # Not updated, still running
        assert results["failed_timeout"] == 0
        assert mock_dep.status == "building"  # Unchanged

    @patch("services.deployment_service.User")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    @patch("services.deployment_service.decrypt_token")
    @patch("services.deployment_service.GitHubActionsService")
    def test_reconcile_no_user_token(self, mock_gh_cls, mock_decrypt, mock_project_cls, 
                                     mock_deployment_cls, mock_db, mock_user_cls):
        """Test reconciliation returns early when no GitHub token available."""
        mock_user = MagicMock()
        mock_user.github_token = None
        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = mock_user
        mock_user_cls.query.filter_by.return_value = mock_user_filter

        results = DeploymentService.reconcile_stale_deployments(mock_user)

        assert results["checked"] == 0
        assert results["updated"] == 0

    @patch("services.deployment_service.User")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    @patch("services.deployment_service.decrypt_token")
    @patch("services.deployment_service.GitHubActionsService")
    def test_reconcile_project_not_found(self, mock_gh_cls, mock_decrypt, mock_project_cls, 
                                         mock_deployment_cls, mock_db, mock_user_cls, mock_user, mock_project):
        """Test reconciliation handles missing project gracefully."""
        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = mock_user
        mock_user_cls.query.filter_by.return_value = mock_user_filter
        mock_decrypt.return_value = "decrypted_token"

        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = None  # Project not found
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_dep = self.make_mock_dep(deployment_id="dep_no_project", status="building", workflow_run_id=12350)
        mock_deployment_cls.query.filter.return_value.all.return_value = [mock_dep]

        results = DeploymentService.reconcile_stale_deployments(mock_user)

        assert results["checked"] == 1
        assert results["updated"] == 0
        assert any(d.get("error") == "Project not found" for d in results["details"])

    @patch("services.deployment_service.User")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    @patch("services.deployment_service.decrypt_token")
    @patch("services.deployment_service.GitHubActionsService")
    def test_reconcile_api_error_on_fetch(self, mock_gh_cls, mock_decrypt, mock_project_cls, 
                                          mock_deployment_cls, mock_db, mock_user_cls, mock_user, mock_project):
        """Test reconciliation handles GitHub API errors gracefully."""
        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = mock_user
        mock_user_cls.query.filter_by.return_value = mock_user_filter
        mock_decrypt.return_value = "decrypted_token"

        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_dep = self.make_mock_dep(deployment_id="dep_api_error", status="building", workflow_run_id=12351)
        mock_deployment_cls.query.filter.return_value.all.return_value = [mock_dep]

        mock_gh = MagicMock()
        mock_gh_cls.return_value = mock_gh
        mock_gh._get.side_effect = Exception("API Error")

        results = DeploymentService.reconcile_stale_deployments(mock_user)

        assert results["checked"] == 1
        assert results["updated"] == 1  # Now marks as failed
        assert results["failed_poll"] == 1
        assert mock_dep.status == "failed"
        assert mock_dep.completed_at is not None
        logs = json.loads(mock_dep.logs_json)
        assert "not found" in logs.get("error", "") or "API Error" in logs.get("error", "")
        assert any("run_not_found" in d.get("reason", "") or "API Error" in d.get("error", "") for d in results["details"])


class TestEmitDeploymentFailed:
    @patch("services.deployment_service.get_orchestrator")
    def test_emit_deployment_failed_real_deployment(self, mock_get_orchestrator):
        """Test that DEPLOYMENT_FAILED event is emitted for real deployment failures."""
        from datetime import datetime, timezone
        
        mock_orchestrator = MagicMock()
        mock_get_orchestrator.return_value = mock_orchestrator

        dep = MagicMock()
        dep.deployment_id = "dep_real_fail"
        dep.repository = "owner/repo"
        dep.environment = "prod"
        dep.commit_sha = "abc123"
        dep.branch = "main"
        dep.project_id = 1
        dep.triggered_by = "user1"

        DeploymentService._emit_deployment_failed(dep, "Health check timeout")

        mock_orchestrator.process_event.assert_called_once()
        event = mock_orchestrator.process_event.call_args[0][0]
        assert event.__class__.__name__ == "DeploymentFailed"
        assert event.metadata["deployment_id"] == "dep_real_fail"
        assert event.metadata["reason"] == "Health check timeout"
        assert event.metadata["repository"] == "owner/repo"
        assert event.metadata["environment"] == "prod"
        assert event.metadata["commit_sha"] == "abc123"
        assert event.metadata["branch"] == "main"
        assert event.metadata["project_id"] == 1
        assert event.metadata["triggered_by"] == "user1"

    @patch("services.deployment_service.get_orchestrator")
    def test_emit_deployment_failed_demo_deployment(self, mock_get_orchestrator):
        """Test that DEPLOYMENT_FAILED event is emitted for demo deployment failures."""
        mock_orchestrator = MagicMock()
        mock_get_orchestrator.return_value = mock_orchestrator

        dep = MagicMock()
        dep.deployment_id = "dep_demo_fail"
        dep.repository = "owner/repo"
        dep.environment = "dev"
        dep.commit_sha = "demo_sha"
        dep.branch = "main"
        dep.project_id = 2
        dep.triggered_by = "demo_user"

        DeploymentService._emit_deployment_failed(dep, "Demo deployment failed intentionally")

        mock_orchestrator.process_event.assert_called_once()
        event = mock_orchestrator.process_event.call_args[0][0]
        assert event.__class__.__name__ == "DeploymentFailed"
        assert event.metadata["deployment_id"] == "dep_demo_fail"
        assert event.metadata["reason"] == "Demo deployment failed intentionally"

    @patch("services.deployment_service.get_orchestrator")
    def test_emit_deployment_failed_handles_orchestrator_error(self, mock_get_orchestrator, caplog):
        """Test that orchestrator errors are logged but don't crash."""
        mock_orchestrator = MagicMock()
        mock_orchestrator.process_event.side_effect = Exception("Orchestrator down")
        mock_get_orchestrator.return_value = mock_orchestrator

        dep = MagicMock()
        dep.deployment_id = "dep_error"
        dep.repository = "owner/repo"
        dep.environment = "dev"
        dep.commit_sha = "abc123"
        dep.branch = "main"
        dep.project_id = 1
        dep.triggered_by = "user1"

        # Should not raise
        DeploymentService._emit_deployment_failed(dep, "Some error")

        assert "Failed to emit DEPLOYMENT_FAILED event" in caplog.text


class TestTriggerDeploymentEmitsFailedEvent:
    @patch("services.deployment_service.User")
    @patch("services.deployment_service.DeploymentService._get_gh_actions")
    @patch("services.deployment_service.db")
    @patch("services.deployment_service.Deployment")
    @patch("services.deployment_service.ConnectedProject")
    @patch("services.deployment_service.get_orchestrator")
    def test_real_deployment_failure_emits_event(
        self, mock_get_orchestrator, mock_project_cls, mock_deployment_cls, 
        mock_db, mock_get_gh, mock_user_cls
    ):
        """Test that failed real deployment triggers DEPLOYMENT_FAILED event."""
        mock_project = MagicMock()
        mock_project.id = 1
        mock_project.github_owner = "owner"
        mock_project.github_repo = "repo"
        mock_project.full_name = "owner/repo"
        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_user = MagicMock()
        mock_user.github_token = "token"
        mock_user_filter = MagicMock()
        mock_user_filter.first.return_value = mock_user
        mock_user_cls.query.filter_by.return_value = mock_user_filter

        mock_gh = MagicMock()
        mock_gh.trigger_workflow_dispatch.side_effect = Exception("GitHub API error")
        mock_get_gh.return_value = mock_gh

        def make_dep(**kwargs):
            d = MagicMock()
            d.id = kwargs.get("id", 1)
            d.deployment_id = kwargs.get("deployment_id", "dep_fail")
            d.project_id = kwargs.get("project_id", 1)
            d.repository = kwargs.get("repository", "owner/repo")
            d.commit_sha = kwargs.get("commit_sha", "abc123")
            d.branch = kwargs.get("branch", "main")
            d.environment = kwargs.get("environment", "dev")
            d.status = kwargs.get("status", "queued")
            d.workflow_run_id = kwargs.get("workflow_run_id", None)
            d.started_at = kwargs.get("started_at", None)
            d.completed_at = kwargs.get("completed_at", None)
            d.triggered_by = kwargs.get("triggered_by", "user1")
            d.rollback_available = kwargs.get("rollback_available", False)
            d.logs_json = kwargs.get("logs_json", "{}")
            d.deployed_by = kwargs.get("deployed_by", "user1")
            d.created_at = kwargs.get("created_at", None)
            return d

        mock_deployment_cls.side_effect = make_dep

        mock_orchestrator = MagicMock()
        mock_get_orchestrator.return_value = mock_orchestrator

        with pytest.raises(DeploymentServiceError):
            DeploymentService.trigger_deployment(
                project_id=1, branch="main", commit_sha="abc123",
                environment="dev", triggered_by="testuser",
            )

        # Verify event was emitted
        mock_orchestrator.process_event.assert_called_once()
        event = mock_orchestrator.process_event.call_args[0][0]
        assert event.__class__.__name__ == "DeploymentFailed"
        assert event.metadata["deployment_id"] == "dep_fail"

    @patch("services.deployment_service.ConnectedProject")
    @patch("services.deployment_service.get_orchestrator")
    def test_demo_deployment_failure_emits_event(self, mock_get_orchestrator, mock_project_cls, app):
        """Test that failed demo deployment triggers DEPLOYMENT_FAILED event."""
        mock_project = MagicMock()
        mock_project.id = 1
        mock_project.github_owner = "owner"
        mock_project.github_repo = "repo"
        mock_project.full_name = "owner/repo"
        mock_project_filter = MagicMock()
        mock_project_filter.first.return_value = mock_project
        mock_project_cls.query.filter_by.return_value = mock_project_filter

        mock_orchestrator = MagicMock()
        mock_get_orchestrator.return_value = mock_orchestrator

        def make_dep(**kwargs):
            d = MagicMock()
            d.id = kwargs.get("id", 1)
            d.deployment_id = kwargs.get("deployment_id", "demo_fail")
            d.project_id = kwargs.get("project_id", 1)
            d.repository = kwargs.get("repository", "owner/repo")
            d.commit_sha = kwargs.get("commit_sha", "demo_sha")
            d.branch = kwargs.get("branch", "main")
            d.environment = kwargs.get("environment", "dev")
            d.status = kwargs.get("status", "building")
            d.workflow_run_id = kwargs.get("workflow_run_id", None)
            d.started_at = kwargs.get("started_at", None)
            d.completed_at = kwargs.get("completed_at", None)
            d.triggered_by = kwargs.get("triggered_by", "user1")
            d.rollback_available = kwargs.get("rollback_available", False)
            d.logs_json = kwargs.get("logs_json", "{}")
            d.deployed_by = kwargs.get("deployed_by", "user1")
            d.created_at = kwargs.get("created_at", None)
            return d

        with app.app_context():
            with patch("services.deployment_service.Deployment", side_effect=make_dep) as mock_dep_cls:
                with patch("services.deployment_service.db"):
                    with patch("services.deployment_service.time.sleep"):  # Skip sleep in demo
                        result = DeploymentService.trigger_deployment(
                            project_id=1, branch="main", commit_sha="demo_sha",
                            environment="dev", triggered_by="testuser",
                            demo_mode=True, force_failure=True,
                        )

            assert result["status"] == "failed"
            mock_orchestrator.process_event.assert_called_once()
            event = mock_orchestrator.process_event.call_args[0][0]
            assert event.__class__.__name__ == "DeploymentFailed"
            assert event.metadata["deployment_id"] == "demo_fail"
