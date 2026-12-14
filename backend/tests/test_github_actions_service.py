import pytest
from unittest.mock import MagicMock, patch
from services.github_auth import PATGitHubAuth
from services.github_actions_service import GitHubActionsService, _format_run, _format_job


@pytest.fixture
def auth():
    return PATGitHubAuth("ghp_fake_token")


@pytest.fixture
def service(auth):
    return GitHubActionsService(auth)


MOCK_RUN_RAW = {
    "id": 12345,
    "name": "CI",
    "workflow_id": 42,
    "head_branch": "main",
    "head_sha": "abc123",
    "status": "completed",
    "conclusion": "success",
    "display_title": "feat: add tests",
    "actor": {"login": "testuser", "avatar_url": "https://avatars.example.com/u/1"},
    "triggering_actor": {"login": "testuser", "avatar_url": "https://avatars.example.com/u/1"},
    "event": "push",
    "run_started_at": "2025-01-01T00:00:00Z",
    "created_at": "2025-01-01T00:00:00Z",
    "updated_at": "2025-01-01T00:01:30Z",
    "html_url": "https://github.com/owner/repo/actions/runs/12345",
    "logs_url": "https://api.github.com/repos/owner/repo/actions/runs/12345/logs",
    "jobs_url": "https://api.github.com/repos/owner/repo/actions/runs/12345/jobs",
}

MOCK_JOB_RAW = {
    "id": 6789,
    "run_id": 12345,
    "name": "test",
    "status": "completed",
    "conclusion": "success",
    "started_at": "2025-01-01T00:00:00Z",
    "completed_at": "2025-01-01T00:01:30Z",
    "html_url": "https://github.com/owner/repo/actions/runs/12345/job/6789",
    "steps": [
        {"name": "Checkout", "status": "completed", "conclusion": "success", "number": 1,
         "started_at": "2025-01-01T00:00:00Z", "completed_at": "2025-01-01T00:00:10Z"},
        {"name": "Test", "status": "completed", "conclusion": "success", "number": 2,
         "started_at": "2025-01-01T00:00:10Z", "completed_at": "2025-01-01T00:01:30Z"},
    ],
}


class TestGetWorkflowRuns:
    def test_returns_formatted_runs(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": [MOCK_RUN_RAW]}
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            runs = service.get_workflow_runs("owner", "repo")
        assert len(runs) == 1
        assert runs[0]["id"] == 12345
        assert runs[0]["conclusion"] == "success"
        assert runs[0]["actor"]["login"] == "testuser"

    def test_passes_per_page_param(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": []}
        with patch("services.github_actions_service.requests.get", return_value=mock_resp) as mock_get:
            service.get_workflow_runs("owner", "repo", per_page=5)
        _, kwargs = mock_get.call_args
        assert kwargs["params"]["per_page"] == 5

    def test_returns_empty_list_when_no_runs(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": []}
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            runs = service.get_workflow_runs("owner", "repo")
        assert runs == []


class TestGetLatestRun:
    def test_returns_formatted_run(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": [MOCK_RUN_RAW]}
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            run = service.get_latest_run("owner", "repo")
        assert run["id"] == 12345
        assert run["head_branch"] == "main"

    def test_returns_empty_dict_when_no_runs(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": []}
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            run = service.get_latest_run("owner", "repo")
        assert run == {}

    def test_requests_per_page_1(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": []}
        with patch("services.github_actions_service.requests.get", return_value=mock_resp) as mock_get:
            service.get_latest_run("owner", "repo")
        assert mock_get.call_args[1]["params"]["per_page"] == 1


class TestGetWorkflowJobs:
    def test_returns_formatted_jobs(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"jobs": [MOCK_JOB_RAW]}
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            jobs = service.get_workflow_jobs("owner", "repo", 12345)
        assert len(jobs) == 1
        assert jobs[0]["id"] == 6789
        assert len(jobs[0]["steps"]) == 2
        assert jobs[0]["duration_seconds"] == 90

    def test_returns_empty_list_when_no_jobs(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"jobs": []}
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            jobs = service.get_workflow_jobs("owner", "repo", 12345)
        assert jobs == []


class TestGetRunLogs:
    def test_returns_log_text(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "=== LOGS ===\nBuild started..."
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            logs = service.get_run_logs("owner", "repo", 12345)
        assert "Build started" in logs

    def test_raises_on_error_status(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 500
        mock_resp.raise_for_status.side_effect = Exception("HTTP 500")
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            with pytest.raises(Exception):
                service.get_run_logs("owner", "repo", 12345)


class TestHttpGetErrors:
    def test_401_raises_permission_error(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            with pytest.raises(PermissionError, match="token is invalid or expired"):
                service._get("/repos/owner/repo/actions/runs")

    def test_403_raises_permission_error(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 403
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            with pytest.raises(PermissionError, match="rate limit exceeded"):
                service._get("/repos/owner/repo/actions/runs")

    def test_404_raises_file_not_found(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 404
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            with pytest.raises(FileNotFoundError, match="GitHub resource not found"):
                service._get("/repos/owner/repo/actions/runs")

    def test_500_raises_http_error(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 500
        mock_resp.raise_for_status.side_effect = Exception("500 Server Error")
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            with pytest.raises(Exception):
                service._get("/repos/owner/repo/actions/runs")


class TestFormatRun:
    def test_formats_all_fields(self):
        result = _format_run(MOCK_RUN_RAW)
        assert result["id"] == 12345
        assert result["name"] == "CI"
        assert result["head_branch"] == "main"
        assert result["head_sha"] == "abc123"
        assert result["status"] == "completed"
        assert result["conclusion"] == "success"
        assert result["duration_seconds"] == 90
        assert result["actor"]["login"] == "testuser"

    def test_missing_actor_returns_none(self):
        raw = {**MOCK_RUN_RAW, "actor": None, "triggering_actor": None}
        result = _format_run(raw)
        assert result["actor"] is None
        assert result["triggering_actor"] is None

    def test_no_duration_when_missing_timestamps(self):
        raw = {**MOCK_RUN_RAW, "run_started_at": None, "created_at": None, "updated_at": None}
        result = _format_run(raw)
        assert result["duration_seconds"] is None


class TestFormatJob:
    def test_formats_all_fields(self):
        result = _format_job(MOCK_JOB_RAW)
        assert result["id"] == 6789
        assert result["name"] == "test"
        assert result["status"] == "completed"
        assert result["conclusion"] == "success"
        assert result["duration_seconds"] == 90
        assert len(result["steps"]) == 2

    def test_no_duration_when_missing_timestamps(self):
        raw = {**MOCK_JOB_RAW, "started_at": None, "completed_at": None}
        result = _format_job(raw)
        assert result["duration_seconds"] is None

    def test_no_steps_when_missing(self):
        raw = {**MOCK_JOB_RAW, "steps": None}
        result = _format_job(raw)
        assert result["steps"] == []

    def test_missing_step_fields(self):
        raw = {**MOCK_JOB_RAW, "steps": [{}]}
        result = _format_job(raw)
        assert result["steps"] == [{"name": None, "status": None, "conclusion": None,
                                     "number": None, "started_at": None, "completed_at": None}]


class TestGetCommitSha:
    def test_returns_sha_from_branch(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"sha": "abc123def456"}
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            sha = service.get_commit_sha("owner", "repo", "main")
        assert sha == "abc123def456"

    def test_passes_branch_in_url(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"sha": "abc"}
        with patch("services.github_actions_service.requests.get", return_value=mock_resp) as mock_get:
            service.get_commit_sha("owner", "repo", "staging")
        assert "commits/staging" in mock_get.call_args[0][0]

    def test_404_raises_file_not_found(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 404
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            with pytest.raises(FileNotFoundError):
                service.get_commit_sha("owner", "repo", "nonexistent-branch")


class TestTriggerWorkflowDispatch:
    def test_triggers_successfully(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 204
        with patch("services.github_actions_service.requests.post", return_value=mock_resp) as mock_post:
            status = service.trigger_workflow_dispatch(
                owner="owner", repo="repo", workflow_id="deploy.yml",
                ref="main", inputs={"environment": "dev", "commit_sha": "abc123"},
            )
        assert status == 204
        args, kwargs = mock_post.call_args
        assert "repos/owner/repo/actions/workflows/deploy.yml/dispatches" in args[0]
        assert kwargs["json"]["ref"] == "main"
        assert kwargs["json"]["inputs"]["environment"] == "dev"
        assert kwargs["json"]["inputs"]["commit_sha"] == "abc123"

    def test_triggers_without_inputs(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 204
        with patch("services.github_actions_service.requests.post", return_value=mock_resp) as mock_post:
            service.trigger_workflow_dispatch(owner="owner", repo="repo", ref="main")
        assert mock_post.call_args[1]["json"] == {"ref": "main"}

    def test_401_raises_permission_error(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        with patch("services.github_actions_service.requests.post", return_value=mock_resp):
            with pytest.raises(PermissionError, match="token is invalid or expired"):
                service.trigger_workflow_dispatch("owner", "repo")

    def test_403_raises_permission_error(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 403
        with patch("services.github_actions_service.requests.post", return_value=mock_resp):
            with pytest.raises(PermissionError, match="rate limit exceeded or workflow disabled"):
                service.trigger_workflow_dispatch("owner", "repo")

    def test_404_raises_file_not_found(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 404
        with patch("services.github_actions_service.requests.post", return_value=mock_resp):
            with pytest.raises(FileNotFoundError, match="Workflow deploy.yml not found"):
                service.trigger_workflow_dispatch("owner", "repo")

    def test_422_raises_value_error(self, service):
        mock_resp = MagicMock()
        mock_resp.status_code = 422
        mock_resp.json.return_value = {"message": "Invalid request.\n\nRequired input 'commit_sha' not provided"}
        with patch("services.github_actions_service.requests.post", return_value=mock_resp):
            with pytest.raises(ValueError, match="GitHub rejected workflow inputs"):
                service.trigger_workflow_dispatch("owner", "repo", inputs={"environment": "dev", "commit_sha": ""})


class TestFindWorkflowRunByDispatch:
    def test_finds_matching_run_by_ref_and_sha(self, service):
        """Test finding a run matching dispatch criteria (ref, sha, time)."""
        dispatch_time = "2025-01-01T00:00:00Z"
        mock_run = {
            **MOCK_RUN_RAW,
            "head_branch": "main",
            "head_sha": "abc123",
            "run_started_at": "2025-01-01T00:00:10Z",
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": [mock_run]}
        
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            run = service.find_workflow_run_by_dispatch(
                owner="owner", repo="repo", workflow_id="deploy.yml",
                ref="main", sha="abc123", since=dispatch_time,
                max_retries=1, retry_interval=0,
            )
        
        assert run["id"] == 12345
        assert run["head_branch"] == "main"
        assert run["head_sha"] == "abc123"

    def test_ignores_run_before_dispatch_time(self, service):
        """Test that runs created before dispatch time are ignored."""
        dispatch_time = "2025-01-01T00:00:10Z"
        mock_run = {
            **MOCK_RUN_RAW,
            "head_branch": "main",
            "head_sha": "abc123",
            "run_started_at": "2025-01-01T00:00:00Z",
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": [mock_run]}
        
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            run = service.find_workflow_run_by_dispatch(
                owner="owner", repo="repo", workflow_id="deploy.yml",
                ref="main", sha="abc123", since=dispatch_time,
                max_retries=1, retry_interval=0,
            )
        
        assert run == {}

    def test_ignores_run_with_different_ref(self, service):
        """Test that runs with different head_branch are ignored."""
        dispatch_time = "2025-01-01T00:00:00Z"
        mock_run = {
            **MOCK_RUN_RAW,
            "head_branch": "feature-branch",
            "head_sha": "abc123",
            "run_started_at": "2025-01-01T00:00:10Z",
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": [mock_run]}
        
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            run = service.find_workflow_run_by_dispatch(
                owner="owner", repo="repo", workflow_id="deploy.yml",
                ref="main", sha="abc123", since=dispatch_time,
                max_retries=1, retry_interval=0,
            )
        
        assert run == {}

    def test_ignores_run_with_different_sha(self, service):
        """Test that runs with different head_sha are ignored."""
        dispatch_time = "2025-01-01T00:00:00Z"
        mock_run = {
            **MOCK_RUN_RAW,
            "head_branch": "main",
            "head_sha": "different_sha",
            "run_started_at": "2025-01-01T00:00:10Z",
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": [mock_run]}
        
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            run = service.find_workflow_run_by_dispatch(
                owner="owner", repo="repo", workflow_id="deploy.yml",
                ref="main", sha="abc123", since=dispatch_time,
                max_retries=1, retry_interval=0,
            )
        
        assert run == {}

    def test_returns_first_matching_run(self, service):
        """Test that the first matching run is returned when multiple exist."""
        dispatch_time = "2025-01-01T00:00:00Z"
        mock_run1 = {
            **MOCK_RUN_RAW,
            "id": 11111,
            "head_branch": "main",
            "head_sha": "abc123",
            "run_started_at": "2025-01-01T00:00:10Z",
        }
        mock_run2 = {
            **MOCK_RUN_RAW,
            "id": 22222,
            "head_branch": "main",
            "head_sha": "abc123",
            "run_started_at": "2025-01-01T00:00:20Z",
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": [mock_run1, mock_run2]}
        
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            run = service.find_workflow_run_by_dispatch(
                owner="owner", repo="repo", workflow_id="deploy.yml",
                ref="main", sha="abc123", since=dispatch_time,
                max_retries=1, retry_interval=0,
            )
        
        assert run["id"] == 11111

    def test_retries_on_empty_response(self, service):
        """Test that the function retries when no matching run is found initially."""
        dispatch_time = "2025-01-01T00:00:00Z"
        
        mock_resp_empty = MagicMock()
        mock_resp_empty.status_code = 200
        mock_resp_empty.json.return_value = {"workflow_runs": []}
        
        mock_run = {
            **MOCK_RUN_RAW,
            "head_branch": "main",
            "head_sha": "abc123",
            "run_started_at": "2025-01-01T00:00:10Z",
        }
        mock_resp_found = MagicMock()
        mock_resp_found.status_code = 200
        mock_resp_found.json.return_value = {"workflow_runs": [mock_run]}
        
        with patch("services.github_actions_service.requests.get", side_effect=[mock_resp_empty, mock_resp_found]):
            run = service.find_workflow_run_by_dispatch(
                owner="owner", repo="repo", workflow_id="deploy.yml",
                ref="main", sha="abc123", since=dispatch_time,
                max_retries=3, retry_interval=0,
            )
        
        assert run["id"] == 12345

    def test_returns_empty_after_max_retries(self, service):
        """Test that empty dict is returned after max retries exceeded."""
        dispatch_time = "2025-01-01T00:00:00Z"
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": []}
        
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            run = service.find_workflow_run_by_dispatch(
                owner="owner", repo="repo", workflow_id="deploy.yml",
                ref="main", sha="abc123", since=dispatch_time,
                max_retries=2, retry_interval=0,
            )
        
        assert run == {}

    def test_works_without_sha_filter(self, service):
        """Test finding run without sha filter (only ref and time)."""
        dispatch_time = "2025-01-01T00:00:00Z"
        mock_run = {
            **MOCK_RUN_RAW,
            "head_branch": "main",
            "head_sha": "abc123",
            "run_started_at": "2025-01-01T00:00:10Z",
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": [mock_run]}
        
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            run = service.find_workflow_run_by_dispatch(
                owner="owner", repo="repo", workflow_id="deploy.yml",
                ref="main", sha=None, since=dispatch_time,
                max_retries=1, retry_interval=0,
            )
        
        assert run["id"] == 12345
        assert run["head_sha"] == "abc123"

    def test_handles_created_at_fallback(self, service):
        """Test that created_at is used when run_started_at is missing."""
        dispatch_time = "2025-01-01T00:00:00Z"
        mock_run = {
            **MOCK_RUN_RAW,
            "head_branch": "main",
            "head_sha": "abc123",
            "run_started_at": None,
            "created_at": "2025-01-01T00:00:10Z",
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"workflow_runs": [mock_run]}
        
        with patch("services.github_actions_service.requests.get", return_value=mock_resp):
            run = service.find_workflow_run_by_dispatch(
                owner="owner", repo="repo", workflow_id="deploy.yml",
                ref="main", sha="abc123", since=dispatch_time,
                max_retries=1, retry_interval=0,
            )
        
        assert run["id"] == 12345

    def test_handles_api_error_gracefully(self, service):
        """Test that API errors are handled and retries continue."""
        dispatch_time = "2025-01-01T00:00:00Z"
        
        mock_resp_error = MagicMock()
        mock_resp_error.status_code = 500
        mock_resp_error.raise_for_status.side_effect = Exception("Server Error")
        
        mock_run = {
            **MOCK_RUN_RAW,
            "head_branch": "main",
            "head_sha": "abc123",
            "run_started_at": "2025-01-01T00:00:10Z",
        }
        mock_resp_ok = MagicMock()
        mock_resp_ok.status_code = 200
        mock_resp_ok.json.return_value = {"workflow_runs": [mock_run]}
        
        with patch("services.github_actions_service.requests.get", side_effect=[mock_resp_error, mock_resp_ok]):
            run = service.find_workflow_run_by_dispatch(
                owner="owner", repo="repo", workflow_id="deploy.yml",
                ref="main", sha="abc123", since=dispatch_time,
                max_retries=3, retry_interval=0,
            )
        
        assert run["id"] == 12345
