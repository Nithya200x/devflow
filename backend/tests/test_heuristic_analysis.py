import pytest

from orchestration.ai.heuristic import ENGINE_NAME, HeuristicAnalyzer


class FakeIncident:
    def __init__(self, **kwargs):
        self._data = {
            "incident_id": "INC-TEST",
            "summary": kwargs.get("summary", "kubernetes: container crashed"),
            "description": kwargs.get("description", ""),
            "category": kwargs.get("category", "kubernetes"),
            "severity": kwargs.get("severity", "high"),
            "repository": "myorg/app",
            "environment": "prod",
            "branch": "main",
        }

    def to_dict(self):
        return dict(self._data)


def _analyze(text_evidence=None, incident=None):
    analyzer = HeuristicAnalyzer()
    return analyzer.analyze(
        incident=incident or FakeIncident(),
        evidence_items=text_evidence or [],
    )


def test_returns_complete_schema():
    result = _analyze()
    for key in (
        "summary",
        "root_cause",
        "confidence",
        "severity",
        "affected_components",
        "possible_causes",
        "suggested_fixes",
        "preventive_actions",
        "similar_patterns",
        "risk_assessment",
        "estimated_resolution_time",
        "requires_human",
        "engine",
    ):
        assert key in result, f"missing key {key}"
    assert result["engine"] == ENGINE_NAME
    assert 0.0 <= result["confidence"] <= 1.0
    assert len(result["suggested_fixes"]) > 0, "should always include what to do"
    assert len(result["preventive_actions"]) > 0


def test_detects_oom_from_logs():
    incident = FakeIncident(
        summary="container memory limit exceeded",
        description="Container: c1, Image: N/A",
    )
    evidence = [{"source": "docker", "data": {"logs": ["OutOfMemoryError: unable to allocate memory"]}}]
    result = _analyze(text_evidence=evidence, incident=incident)
    assert result["root_cause"] == "Container exceeded its memory limit and was killed by the OOM killer"
    assert result["severity"] == "critical"


def test_detects_oom_from_exit_code_137():
    incident = FakeIncident(description="Exit Code: 137\nReason: OOMKilled")
    result = _analyze(incident=incident)
    assert "OOM killer" in result["root_cause"]


def test_detects_crash_loop_backoff():
    incident = FakeIncident(
        description="Reason: CrashLoopBackOff\nRestart Count: 5",
    )
    result = _analyze(incident=incident)
    assert "CrashLoopBackOff" in result["root_cause"]
    assert any("kubectl logs" in f for f in result["suggested_fixes"])


def test_detects_image_pull_failure():
    incident = FakeIncident(
        description="Reason: ImagePullBackOff\nImage: myorg/app:latest",
    )
    result = _analyze(incident=incident)
    assert "image" in result["root_cause"].lower()
    assert any("manifest" in f or "secret" in f.lower() for f in result["suggested_fixes"])


def test_detects_high_cpu_from_proetheus_category():
    incident = FakeIncident(category="prometheus", description="CPU Usage: 95.0%\nThreshold: 80.0")
    result = _analyze(incident=incident)
    assert "cpu" in result["root_cause"].lower()


def test_nonzero_exit_code_uses_container_failure():
    incident = FakeIncident(description="Exit Code: 1")
    result = _analyze(incident=incident)
    assert "non-zero exit code" in result["root_cause"]
    assert result["severity"] == "high"


def test_github_category_falls_back_to_deployment_failure():
    incident = FakeIncident(category="github", summary="Deployment of myorg/app failed")
    result = _analyze(incident=incident)
    assert "deployment" in result["root_cause"].lower() or "pipeline" in result["root_cause"].lower()


def test_unknown_incident_returns_generic_actionable_analysis():
    incident = FakeIncident(category="weird", description="")
    result = _analyze(incident=incident)
    assert result["root_cause"]
    assert len(result["suggested_fixes"]) >= 1
    assert result["requires_human"] is True


def test_confidence_bounded():
    incident = FakeIncident(
        description="Reason: CrashLoopBackOff\nRestart Count: 5\ncontainer crashed loop backoff restarting",
    )
    result = _analyze(incident=incident)
    assert 0.55 <= result["confidence"] <= 0.95


def test_affected_components_include_repository():
    result = _analyze()
    assert any("myorg/app" in c for c in result["affected_components"])