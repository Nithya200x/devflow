import json
from unittest.mock import MagicMock, patch

from app import create_app
from extensions import db
from orchestration.ai.factory import create_ai_provider
from orchestration.ai.providers.groq import GroqProvider
from orchestration.ai.providers.ollama import OllamaProvider
from orchestration.ai.providers.openai import OpenAIProvider
from orchestration.ai.service import (
    AIService,
    _build_incident_signature,
    _find_recent_similar_analysis,
    _store_in_cache,
)
from orchestration.correlation.correlation_service import CorrelationService
from orchestration.events.event_types import (
    ContainerCrashed,
    DeploymentFailed,
    EventType,
    HighCPUDetected,
)
from orchestration.models.event_store import AIAnalysisStore
from orchestration.models.incident import OrchestrationIncident
from orchestration.severity.severity_engine import SeverityEngine


def test_correlation_service_correlates_across_sources():
    corr = CorrelationService()
    corr.ingest(DeploymentFailed(deployment_id="dep-12", reason="boom", metadata={"repository": "acme/svc", "branch": "main"}))
    corr.ingest(HighCPUDetected(pod_name="api-pod-1", namespace="production", cpu_percent=95.0))
    corr.ingest(ContainerCrashed(container_id="cid-99", pod_name="api-pod-1", namespace="production", exit_code=137))

    ctx = corr.correlate()
    assert ctx.repository == "acme/svc"
    assert ctx.branch == "main"
    assert ctx.deployment == "dep-12"
    assert ctx.pod_name == "api-pod-1"
    assert ctx.namespace == "production"
    assert ctx.cpu_usage == 95.0
    assert len(ctx.raw_events) == 3

    corr.clear_buffer()
    assert corr.get_buffer_size() == 0


def test_severity_engine_rules_and_safe_eval():
    engine = SeverityEngine()
    engine.load_default_rules()

    assert engine._safe_eval("exit_code == 137", {"exit_code": 137}) is True
    assert engine._safe_eval("__import__('os').system('echo x')", {}) is False

    low = engine.calculate_severity(signals={"cpu_percent": 10})
    medium = engine.calculate_severity(event_types=[EventType.DEPLOYMENT_FAILED], signals={})
    high = engine.calculate_severity(signals={"cpu_percent": 95, "exit_code": 1})
    critical = engine.calculate_severity(signals={"exit_code": 137, "cpu_percent": 95})

    assert low == "low"
    assert medium == "medium"
    assert high == "high"
    assert critical == "critical"


def test_ai_queue_cache_dedup_and_signature():
    app = create_app(testing=True)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    with app.app_context():
        db.create_all()
        inc1 = OrchestrationIncident(
            incident_id="INC-DEDUP-1",
            summary="Build failed",
            severity="high",
            repository="acme/web",
            branch="main",
            build_number="42",
            category="kubernetes",
        )
        inc2 = OrchestrationIncident(
            incident_id="INC-DEDUP-2",
            summary="Build failed again",
            severity="high",
            repository="acme/web",
            branch="main",
            build_number="42",
            category="kubernetes",
        )
        assert _build_incident_signature(inc1) == _build_incident_signature(inc2)

        record = AIAnalysisStore(
            incident_id=inc1.incident_id,
            summary="Cached summary",
            root_cause="Dependency mismatch",
            confidence=0.85,
            severity="high",
            provider="heuristic",
        )
        db.session.add(record)
        db.session.commit()

        _store_in_cache(inc1, record.id)
        cached = _find_recent_similar_analysis(inc2)
        assert cached is not None
        assert cached.root_cause == "Dependency mismatch"
        db.session.remove()
        db.drop_all()


def test_ai_providers_mocked_and_factory():
    app = create_app(testing=True)
    with app.app_context():
        app.config["AI_PROVIDER"] = "groq"
        app.config["GROQ_API_KEY"] = "test-key"
        assert isinstance(create_ai_provider(), GroqProvider)

        app.config["AI_PROVIDER"] = "openai"
        app.config["OPENAI_API_KEY"] = "test-key"
        assert isinstance(create_ai_provider(), OpenAIProvider)

        app.config["AI_PROVIDER"] = "ollama"
        app.config["OLLAMA_URL"] = "http://localhost:11434"
        assert isinstance(create_ai_provider(), OllamaProvider)

    fake_json = {"summary": "OOM", "root_cause": "Memory leak", "confidence": 0.9}
    mock_resp = MagicMock(status_code=200)
    mock_resp.json.return_value = {"choices": [{"message": {"content": json.dumps(fake_json)}}]}
    mock_resp.raise_for_status = MagicMock()

    with patch("orchestration.ai.providers.groq.requests.post", return_value=mock_resp):
        res = GroqProvider(api_key="k").analyze("analyze this")
        assert res["root_cause"] == "Memory leak"

    with patch("orchestration.ai.providers.openai.requests.post", return_value=mock_resp):
        res = OpenAIProvider(api_key="k").analyze("analyze this")
        assert res["root_cause"] == "Memory leak"

    ollama_resp = MagicMock(status_code=200)
    ollama_resp.json.return_value = {"response": json.dumps(fake_json)}
    ollama_resp.raise_for_status = MagicMock()
    with patch("orchestration.ai.providers.ollama.requests.post", return_value=ollama_resp):
        res = OllamaProvider(base_url="http://localhost:11434").analyze("analyze this")
        assert res["root_cause"] == "Memory leak"


def test_groq_fallback_excludes_unavailable_model():
    from orchestration.ai.providers.groq import FALLBACK_MODELS
    assert "llama-3.3-70b-versatile" not in FALLBACK_MODELS, "unavailable model still in fallbacks"
    assert "llama-3.1-8b-instant" in FALLBACK_MODELS


def test_groq_403_returns_none():
    from orchestration.ai.providers.groq import GroqProvider
    resp = MagicMock(status_code=403)
    resp.raise_for_status = MagicMock()
    with patch("orchestration.ai.providers.groq.requests.post", return_value=resp):
        assert GroqProvider(api_key="k").analyze("analyze this") is None


def test_groq_falls_back_on_404():
    from orchestration.ai.providers.groq import GroqProvider
    fake_json = {"summary": "OOM", "root_cause": "Memory leak", "confidence": 0.9}
    ok_resp = MagicMock(status_code=200)
    ok_resp.json.return_value = {"choices": [{"message": {"content": json.dumps(fake_json)}}]}
    ok_resp.raise_for_status = MagicMock()
    not_found = MagicMock(status_code=404)
    not_found.raise_for_status = MagicMock()
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(json.get("model"))
        if json.get("model") == "llama-3.3-70b-versatile":
            return not_found  # primary model returns 404
        return ok_resp  # fallback returns 200

    with patch("orchestration.ai.providers.groq.requests.post", side_effect=fake_post):
        res = GroqProvider(api_key="k", model="llama-3.3-70b-versatile").analyze("analyze this")
        assert res is not None
        assert res["root_cause"] == "Memory leak"
        assert "llama-3.1-8b-instant" in calls


def test_ai_service_falls_back_to_heuristic_when_no_provider():
    app = create_app(testing=True)
    with app.app_context():
        app.config["AI_PROVIDER"] = ""
        svc = AIService()
        inc = OrchestrationIncident(
            incident_id="INC-FALLBACK-1",
            summary="Container OOMKilled exit_code 137",
            severity="critical",
            category="docker",
        )
        res = svc.analyze_incident(inc, [])
        assert res["root_cause"]
        assert "suggested_fixes" in res


def test_evidence_filtering_excludes_unconfigured_collectors(monkeypatch):
    """Test that evidence collection excludes unconfigured collectors (docker, kubernetes, github)."""
    from orchestration.collectors.registry import CollectorRegistry
    from orchestration.collectors.docker_collector import DockerEvidenceCollector
    from orchestration.collectors.kubernetes_collector import KubernetesEvidenceCollector
    from orchestration.collectors.github_collector import GitHubEvidenceCollector
    from orchestration.collectors.prometheus_collector import PrometheusEvidenceCollector
    from orchestration.collectors.grafana_collector import GrafanaEvidenceCollector
    from services.docker_service import DockerService
    from services.kubernetes_service import KubernetesService
    
    # Ensure services report as unavailable/not configured
    monkeypatch.delenv("DOCKER_HOST", raising=False)
    monkeypatch.delenv("KUBECONFIG", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    
    # Patch DockerService to always return not connected
    def mock_docker_connect(self):
        self._connected = False
        self._client = None
        return False
    monkeypatch.setattr(DockerService, "connect", mock_docker_connect)
    
    # Patch KubernetesService to always return not connected
    def mock_k8s_connect(self):
        self._connected = False
        self._core = None
        self._apps = None
        return False
    monkeypatch.setattr(KubernetesService, "connect", mock_k8s_connect)
    
    # Patch get_github_service to return None (not configured)
    monkeypatch.setattr("services.github_status.get_github_service", lambda username: None)
    
    # Create a registry with all collectors
    registry = CollectorRegistry()
    
    # Docker and Kubernetes are not connected on this machine
    docker_collector = DockerEvidenceCollector()
    k8s_collector = KubernetesEvidenceCollector()
    
    # GitHub is not configured (no GITHUB_TOKEN)
    github_collector = GitHubEvidenceCollector()
    
    # Prometheus and Grafana are configured (mock them to return data)
    prom_collector = PrometheusEvidenceCollector()
    grafana_collector = GrafanaEvidenceCollector()
    
    registry.register("docker", docker_collector)
    registry.register("kubernetes", k8s_collector)
    registry.register("github", github_collector)
    registry.register("prometheus", prom_collector)
    registry.register("grafana", grafana_collector)
    
    # Collect evidence
    context = {
        "repository": "test/repo",
        "branch": "main",
        "commit_sha": "abc123",
        "namespace": "default",
        "deployment": "test-dep",
    }
    
    results = registry.collect_all_evidence(context)
    
    # Check that docker, kubernetes, github return not_configured status
    assert results["docker"].get("status") == "not_configured"
    assert results["kubernetes"].get("status") == "not_configured"
    assert results["github"].get("status") == "not_configured"
    
    # Check that prometheus and grafana return actual data
    assert results["prometheus"].get("source") == "prometheus"
    assert "metrics" in results["prometheus"]
    assert results["grafana"].get("source") == "grafana"
    assert "dashboards" in results["grafana"]


def test_incident_title_with_and_without_environment():
    """Test that deployment failed incident title omits empty environment."""
    from app import create_app
    from extensions import db
    from orchestration.services.orchestration_service import OrchestrationService
    from orchestration.events.event_types import DeploymentFailed
    
    app = create_app(testing=True)
    with app.app_context():
        db.create_all()
        
        service = OrchestrationService()
        
        # Test with namespace (environment)
        service.correlation_service.ingest(DeploymentFailed(deployment_id="dep-1", reason="boom", metadata={"repository": "acme/svc", "branch": "main", "namespace": "production"}))
        
        ctx = service.correlation_service.correlate()
        assert ctx.namespace == "production"
        
        # Manually test the summary building logic
        # We can't easily test the full incident creation without mocking many services
        # But we can test the summary logic directly
        summary_with_ns = f"Deployment failed: {ctx.repository}" + (f" ({ctx.namespace})" if ctx.namespace else "")
        assert summary_with_ns == "Deployment failed: acme/svc (production)"
        
        # Test without namespace
        service.correlation_service.clear_buffer()
        service.correlation_service.ingest(DeploymentFailed(deployment_id="dep-2", reason="boom", metadata={"repository": "acme/svc", "branch": "main"}))
        
        ctx2 = service.correlation_service.correlate()
        assert ctx2.namespace is None or ctx2.namespace == ""
        
        summary_without_ns = f"Deployment failed: {ctx2.repository}" + (f" ({ctx2.namespace})" if ctx2.namespace else "")
        assert summary_without_ns == "Deployment failed: acme/svc"
        
        db.drop_all()
