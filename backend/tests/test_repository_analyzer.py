from unittest.mock import patch

from orchestration.ai.repository_analyzer import (
    RepositoryAnalyzer,
    _empty_analysis_result,
    _parse_problems,
    get_repository_analyzer,
)


class TestEmptyAnalysisResult:
    def test_returns_insufficient_data_structure(self):
        result = _empty_analysis_result("org/repo", "Insufficient evidence")
        assert result["repository"] == "org/repo"
        assert result["problems"] == []
        assert result["confidence"] == 0.0
        assert "Insufficient evidence" in result["summary"]
        assert result["analysis_source"] == "devflow-ai-repository-analysis"


class TestParseProblems:
    def test_parses_problem_list(self):
        result = {
            "problems": [
                {
                    "repository": "org/repo",
                    "problem_title": "Workflow failure",
                    "severity": "high",
                    "error_message": "Build failed",
                    "probable_root_cause": "Dependency issue",
                    "recommended_solution": "Fix dependency",
                    "remediation_steps": ["Step 1", "Step 2"],
                    "file_path": "src/app.py",
                    "suggested_code_correction": "pip install foo",
                    "analysis_timestamp": "2026-01-01T00:00:00Z",
                    "analysis_source": "devflow-ai-repository-analysis",
                    "confidence": 0.8,
                },
            ],
            "summary": "1 problem",
            "confidence": 0.8,
        }
        problems = _parse_problems(result, "org/repo")
        assert len(problems) == 1
        assert problems[0]["repository"] == "org/repo"
        assert problems[0]["problem_title"] == "Workflow failure"
        assert problems[0]["severity"] == "high"
        assert problems[0]["confidence"] == 0.8

    def test_handles_non_dict_problem(self):
        result = {"problems": ["not a dict", None, 42]}
        problems = _parse_problems(result, "org/repo")
        assert problems == []

    def test_handles_missing_problems_key(self):
        result = {"summary": "none"}
        problems = _parse_problems(result, "org/repo")
        assert problems == []


class TestRepositoryAnalyzerHeuristic:
    def test_detects_workflow_failure(self):
        analyzer = RepositoryAnalyzer()
        evidence = {
            "repository": "org/repo",
            "collected_at": "2026-01-01T00:00:00Z",
            "sources": {
                "workflow_runs": {
                    "status": "ok",
                    "data": {
                        "total_runs": 10,
                        "failed_runs": 2,
                        "failed_runs_detail": [
                            {
                                "id": 123,
                                "run_number": 5,
                                "name": "CI",
                                "head_branch": "main",
                                "conclusion": "failure",
                                "event": "push",
                                "html_url": "https://github.com/org/repo/actions/runs/123",
                            },
                        ],
                        "runs": [],
                    },
                },
            },
        }
        result = analyzer._heuristic_analyze("org/repo", evidence, [])
        assert len(result["problems"]) >= 1
        assert result["problems"][0]["severity"] == "high"
        assert "workflow" in result["problems"][0]["problem_title"].lower()
        assert result["problems"][0]["file_path"] == ''
        assert result["problems"][0]["suggested_code_correction"] == ''

    def test_detects_failed_deployment(self):
        analyzer = RepositoryAnalyzer()
        evidence = {
            "repository": "org/repo",
            "collected_at": "2026-01-01T00:00:00Z",
            "sources": {
                "deployments": {
                    "status": "ok",
                    "data": [
                        {
                            "deployment_id": "dep-1",
                            "environment": "production",
                            "branch": "main",
                            "status": "failed",
                            "commit_sha": "abc123def456",
                            "commit_message": "Fix bug",
                            "workflow_run_id": 456,
                        },
                    ],
                },
            },
        }
        result = analyzer._heuristic_analyze("org/repo", evidence, [])
        assert len(result["problems"]) >= 1
        assert "deployment" in result["problems"][0]["problem_title"].lower()
        assert result["problems"][0]["severity"] == "high"

    def test_detects_open_incident(self):
        analyzer = RepositoryAnalyzer()
        evidence = {
            "repository": "org/repo",
            "collected_at": "2026-01-01T00:00:00Z",
            "sources": {
                "incidents": {
                    "status": "ok",
                    "data": [
                        {
                            "incident_id": "INC-1",
                            "summary": "High latency on checkout",
                            "severity": "critical",
                            "status": "open",
                            "category": "performance",
                            "root_cause": "Database connection pool exhaustion",
                        },
                    ],
                },
            },
        }
        result = analyzer._heuristic_analyze("org/repo", evidence, [])
        assert len(result["problems"]) >= 1
        assert result["problems"][0]["severity"] == "critical"

    def test_no_problems_when_no_evidence(self):
        analyzer = RepositoryAnalyzer()
        evidence = {
            "repository": "org/repo",
            "collected_at": "2026-01-01T00:00:00Z",
            "sources": {},
        }
        result = analyzer._heuristic_analyze("org/repo", evidence, [])
        assert result["problems"] == []
        assert "No actionable problems" in result["summary"]

    def test_get_repository_analyzer_singleton(self):
        a1 = get_repository_analyzer()
        a2 = get_repository_analyzer()
        assert a1 is a2


class TestRepositoryAnalyzerWithMockedProvider:
    def test_analyze_repository_uses_heuristic_when_no_provider(self):
        analyzer = RepositoryAnalyzer()
        with patch.object(analyzer, "_get_provider", return_value=None):
            with patch(
                "orchestration.ai.repository_analyzer.RepositoryEvidenceCollector"
            ) as mock_collector:
                instance = mock_collector.return_value
                instance.collect.return_value = {
                    "repository": "org/repo",
                    "collected_at": "2026-01-01T00:00:00Z",
                    "sources": {
                        "github_repo": {"status": "ok", "data": {"name": "repo"}},
                    },
                }
                instance.has_evidence.return_value = True
                result = analyzer.analyze_repository("org", "repo")
                assert result["repository"] == "org/repo"
                assert result["_engine"] == "heuristic"

    def test_analyze_repository_returns_empty_when_no_evidence(self):
        analyzer = RepositoryAnalyzer()
        with patch.object(analyzer, "_get_provider", return_value=None):
            with patch(
                "orchestration.ai.repository_analyzer.RepositoryEvidenceCollector"
            ) as mock_collector:
                instance = mock_collector.return_value
                instance.collect.return_value = {
                    "repository": "org/repo",
                    "collected_at": "2026-01-01T00:00:00Z",
                    "sources": {},
                }
                instance.has_evidence.return_value = False
                result = analyzer.analyze_repository("org", "repo")
                assert result["problems"] == []
                assert result["confidence"] == 0.0
                assert "Insufficient evidence" in result["summary"]
