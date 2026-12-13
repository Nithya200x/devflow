import os
import sys
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))

import pytest
from app import create_app
from extensions import db
from models import User
from orchestration.events.event_types import DeploymentFailed
from orchestration.notifications.providers import (
    SlackNotificationProvider,
    SMTPNotificationProvider,
    WebhookNotificationProvider,
)


@pytest.fixture
def app_ctx():
    os.environ["DATABASE_URL"] = "sqlite:///:memory:"
    os.environ["JWT_SECRET_KEY"] = "test-notification-secret-key-123456"
    app = create_app(testing=True)
    with app.app_context():
        db.create_all()
        user = User(name="Tester", email="t@example.com", username="notify_tester", role="developer")
        user.set_password("StrongPass123")
        db.session.add(user)
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def auth_headers(app_ctx):
    client = app_ctx.test_client()
    from flask_jwt_extended import create_access_token
    token = create_access_token(identity="notify_tester", additional_claims={"role": "developer"})
    return client, {"Authorization": f"Bearer {token}"}


def test_slack_provider_sends_and_handles_errors():
    provider = SlackNotificationProvider(webhook_url="https://hooks.slack.test/T000/B000")
    incident = {
        "incident_id": "INC-101",
        "summary": "Build failed on main",
        "severity": "high",
        "status": "open",
        "repository": "acme/web",
        "environment": "production",
    }

    ok_resp = MagicMock(status_code=200)
    with patch("orchestration.notifications.providers.requests.post", return_value=ok_resp) as post:
        assert provider.send_incident_notification(incident) is True
        post.assert_called_once()
        payload = post.call_args.kwargs["json"]
        assert "INC-101" in payload["text"]

    err_resp = MagicMock(status_code=500)
    with patch("orchestration.notifications.providers.requests.post", return_value=err_resp):
        assert provider.send_resolution_notification(incident) is False
        assert "500" in provider.last_error


def test_webhook_provider_sends_secret_header_and_json():
    provider = WebhookNotificationProvider(
        webhook_url="https://example.test/webhook",
        secret="top-secret",
    )
    incident = {
        "incident_id": "INC-202",
        "summary": "Container crashed",
        "severity": "critical",
        "status": "open",
    }

    ok_resp = MagicMock(status_code=202)
    with patch("orchestration.notifications.providers.requests.post", return_value=ok_resp) as post:
        assert provider.send_incident_notification(incident) is True
        kwargs = post.call_args.kwargs
        assert kwargs["headers"]["X-DevFlow-Notification-Secret"] == "top-secret"
        assert kwargs["json"]["event"] == "incident.created"
        assert kwargs["json"]["incident_id"] == "INC-202"


def test_smtp_provider_mocked():
    provider = SMTPNotificationProvider()
    cfg = {
        "smtp_server": "smtp.example.test",
        "smtp_port": 587,
        "smtp_from": "devflow@example.test",
        "recipient": "oncall@example.test",
    }
    incident = {"incident_id": "INC-303", "summary": "Pod OOM", "severity": "critical"}
    mock_smtp = MagicMock()
    with patch("orchestration.notifications.providers.smtplib.SMTP") as smtp_cls:
        smtp_cls.return_value.__enter__.return_value = mock_smtp
        assert provider.send_incident_notification(incident, config=cfg) is True
        mock_smtp.starttls.assert_called_once()
        mock_smtp.send_message.assert_called_once()


def test_incident_created_and_resolved_trigger_notifications_and_respect_threshold(auth_headers):
    client, headers = auth_headers

    # Configure webhook provider enabled with min_severity=medium
    res = client.patch(
        "/api/v1/orchestration/notifications/providers/webhook",
        json={
            "enabled": True,
            "min_severity": "medium",
            "config": {"webhook_url": "https://hooks.example.test/notify"},
        },
        headers=headers,
    )
    assert res.status_code == 200
    assert res.get_json()["provider"]["enabled"] is True
    assert res.get_json()["provider"]["configured"] is True

    from routes.orchestration import _service

    ok_resp = MagicMock(status_code=200)
    with patch("orchestration.notifications.providers.requests.post", return_value=ok_resp) as post, \
         patch("orchestration.ai.service.trigger_ai_analysis"):
        # Trigger a DeploymentFailed event (high/critical severity)
        event = DeploymentFailed(
            deployment_id="dep-1",
            reason="exit code 1",
            metadata={"repository": "acme/api", "branch": "main"},
        )
        incident = _service.process_event(event)
        assert incident is not None
        assert post.call_count >= 1
        assert post.call_args.kwargs["json"]["event"] == "incident.created"

        # Resolve the incident -> should fire incident.resolved notification
        resolved = _service.resolve_incident(incident.incident_id, "Fixed config")
        assert resolved.status == "resolved"
        assert post.call_args.kwargs["json"]["event"] == "incident.resolved"

    # Check DB delivery logs via API
    logs_res = client.get("/api/v1/orchestration/notifications/logs", headers=headers)
    assert logs_res.status_code == 200
    logs = logs_res.get_json()["logs"]
    event_types = [log["event_type"] for log in logs]
    assert "incident_created" in event_types
    assert "incident_resolved" in event_types


def test_severity_threshold_skips_low_severity_incident(auth_headers):
    client, headers = auth_headers
    client.patch(
        "/api/v1/orchestration/notifications/providers/slack",
        json={
            "enabled": True,
            "min_severity": "critical",
            "config": {"webhook_url": "https://hooks.slack.test/abc"},
        },
        headers=headers,
    )

    from routes.orchestration import _service
    from orchestration.notifications.manager import notify_incident_created

    with patch("orchestration.notifications.providers.requests.post") as post:
        results = notify_incident_created(
            _service.notification_service,
            {"incident_id": "INC-LOW-1", "severity": "low", "summary": "Minor warning"},
        )
        post.assert_not_called()
        slack_logs = [r for r in results if r["provider_name"] == "slack"]
        assert slack_logs and slack_logs[0]["status"] == "skipped"


def test_notification_routes_test_and_alertmanager_config(auth_headers):
    client, headers = auth_headers

    prov_res = client.get("/api/v1/orchestration/notifications/providers", headers=headers)
    assert prov_res.status_code == 200
    names = [p["provider_name"] for p in prov_res.get_json()["providers"]]
    assert set(["slack", "webhook", "smtp"]).issubset(set(names))

    client.patch(
        "/api/v1/orchestration/notifications/providers/slack",
        json={"enabled": True, "config": {"webhook_url": "https://hooks.slack.test/xyz"}},
        headers=headers,
    )

    ok_resp = MagicMock(status_code=200)
    with patch("orchestration.notifications.providers.requests.post", return_value=ok_resp):
        test_res = client.post(
            "/api/v1/orchestration/notifications/test",
            json={"provider_name": "slack"},
            headers=headers,
        )
        assert test_res.status_code == 200
        results = test_res.get_json()["results"]
        assert len(results) == 1
        assert results[0]["status"] == "sent"

    am_res = client.get("/api/v1/alertmanager/notifications", headers=headers)
    assert am_res.status_code == 200
    assert "receivers" in am_res.get_json()
