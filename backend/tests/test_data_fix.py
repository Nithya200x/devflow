"""
Tests for data fix utilities.
"""
import pytest
from app import create_app
from extensions import db
from orchestration.models.event_store import AIAnalysisStore
from src.services.data_fix import classify_root_cause, reclassify_unknown_categories, get_category_stats


@pytest.fixture
def app():
    application = create_app(testing=True)
    with application.app_context():
        db.create_all()
        yield application
        db.drop_all()


class TestClassifyRootCause:
    """Tests for the classify_root_cause function."""

    def test_deployment_failure_keywords(self):
        assert classify_root_cause("Deployment failed due to timeout") == "Deployment Failure"
        assert classify_root_cause("CI/CD pipeline build failed") == "Deployment Failure"
        assert classify_root_cause("GitHub Actions workflow error") == "Deployment Failure"

    def test_container_failure_keywords(self):
        assert classify_root_cause("Pod OOMKilled") == "Container Failure"
        assert classify_root_cause("Container crashloop backoff") == "Container Failure"
        assert classify_root_cause("Docker container exit code 137") == "Container Failure"

    def test_resource_exhaustion_keywords(self):
        assert classify_root_cause("Out of memory error") == "Resource Exhaustion"
        assert classify_root_cause("CPU throttling detected") == "Resource Exhaustion"

    def test_network_issue_keywords(self):
        assert classify_root_cause("DNS resolution timeout") == "Network Issue"
        assert classify_root_cause("Connection refused") == "Network Issue"

    def test_configuration_error_keywords(self):
        assert classify_root_cause("Missing environment variable") == "Configuration Error"
        assert classify_root_cause("Invalid YAML config") == "Configuration Error"

    def test_dependency_failure_keywords(self):
        assert classify_root_cause("Package version conflict") == "Dependency Failure"
        assert classify_root_cause("Import error module not found") == "Dependency Failure"

    def test_infrastructure_failure_keywords(self):
        assert classify_root_cause("Node not ready") == "Infrastructure Failure"
        assert classify_root_cause("Control plane unavailable") == "Infrastructure Failure"

    def test_empty_root_cause(self):
        assert classify_root_cause("") == "Unclassified"
        assert classify_root_cause(None) == "Unclassified"

    def test_no_matching_keywords(self):
        assert classify_root_cause("Something completely unrelated") == "Unclassified"


class TestReclassifyUnknownCategories:
    """Tests for the reclassify_unknown_categories function."""

    def test_reclassifies_unknown_category(self, app):
        with app.app_context():
            # Create analysis with Unknown category
            analysis1 = AIAnalysisStore(
                incident_id="INC-TEST-1",
                root_cause="Deployment failed due to timeout",
                category="Unknown",
                confidence=0.8,
                severity="high",
            )
            # Create analysis with empty category
            analysis2 = AIAnalysisStore(
                incident_id="INC-TEST-2",
                root_cause="Pod OOMKilled",
                category="",
                confidence=0.7,
                severity="critical",
            )
            # Create analysis with null category
            analysis3 = AIAnalysisStore(
                incident_id="INC-TEST-3",
                root_cause="DNS resolution timeout",
                category=None,
                confidence=0.6,
                severity="medium",
            )
            # Create analysis with valid category (should be skipped)
            analysis4 = AIAnalysisStore(
                incident_id="INC-TEST-4",
                root_cause="Some other issue",
                category="Deployment Failure",
                confidence=0.9,
                severity="high",
            )
            db.session.add_all([analysis1, analysis2, analysis3, analysis4])
            db.session.commit()

            # Run reclassification
            counts = reclassify_unknown_categories()

            # Check results
            assert counts["updated"] == 3
            assert counts["skipped"] == 0
            assert counts["unclassified"] == 0

            # Verify categories
            a1 = AIAnalysisStore.query.filter_by(incident_id="INC-TEST-1").first()
            a2 = AIAnalysisStore.query.filter_by(incident_id="INC-TEST-2").first()
            a3 = AIAnalysisStore.query.filter_by(incident_id="INC-TEST-3").first()
            a4 = AIAnalysisStore.query.filter_by(incident_id="INC-TEST-4").first()

            assert a1.category == "Deployment Failure"
            assert a2.category == "Container Failure"
            assert a3.category == "Network Issue"
            assert a4.category == "Deployment Failure"  # unchanged

    def test_fallback_to_unclassified(self, app):
        with app.app_context():
            # Create analysis with no matching keywords
            analysis = AIAnalysisStore(
                incident_id="INC-TEST-5",
                root_cause="Something completely unrelated with no keywords",
                category="Unknown",
                confidence=0.5,
                severity="low",
            )
            db.session.add(analysis)
            db.session.commit()

            counts = reclassify_unknown_categories()

            assert counts["unclassified"] == 1
            assert counts["updated"] == 0

            a = AIAnalysisStore.query.filter_by(incident_id="INC-TEST-5").first()
            assert a.category == "Unclassified"

    def test_idempotent(self, app):
        with app.app_context():
            # Create analysis with Unknown category
            analysis = AIAnalysisStore(
                incident_id="INC-TEST-6",
                root_cause="Deployment failed",
                category="Unknown",
                confidence=0.8,
                severity="high",
            )
            db.session.add(analysis)
            db.session.commit()

            # Run once
            counts1 = reclassify_unknown_categories()
            assert counts1["updated"] == 1

            # Run again - should be idempotent (no changes)
            counts2 = reclassify_unknown_categories()
            assert counts2["updated"] == 0
            assert counts2["skipped"] >= 0  # Already has correct category, may be 0 or 1
            # Verify category is still correct
            a = AIAnalysisStore.query.filter_by(incident_id="INC-TEST-6").first()
            assert a.category == "Deployment Failure"


class TestGetCategoryStats:
    """Tests for get_category_stats function."""

    def test_returns_distribution(self, app):
        with app.app_context():
            stats = get_category_stats()
            assert isinstance(stats, dict)