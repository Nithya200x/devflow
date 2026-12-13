from email.message import EmailMessage
import logging
import os
import smtplib
from typing import Any, Dict, List
import requests

from orchestration.interfaces.notification_interface import NotificationProvider
from utils.time import to_iso

logger = logging.getLogger(__name__)


def _incident_field(incident: Any, key: str, default: Any = "") -> Any:
    if isinstance(incident, dict):
        return incident.get(key, default)
    return getattr(incident, key, default)


def _incident_to_dict(incident: Any) -> Dict[str, Any]:
    if isinstance(incident, dict):
        return dict(incident)
    if hasattr(incident, "to_dict"):
        return incident.to_dict()
    return {
        "incident_id": _incident_field(incident, "incident_id", ""),
        "summary": _incident_field(incident, "summary", ""),
        "severity": _incident_field(incident, "severity", "medium"),
        "status": _incident_field(incident, "status", "open"),
        "repository": _incident_field(incident, "repository", ""),
        "environment": _incident_field(incident, "environment", ""),
        "category": _incident_field(incident, "category", ""),
    }


class SlackNotificationProvider(NotificationProvider):
    """Slack incoming-webhook notification provider."""

    def __init__(self, webhook_url: str = "", timeout: int = 10):
        self._webhook_url = webhook_url
        self._timeout = timeout
        self.last_error = ""

    def get_provider_name(self) -> str:
        return "slack"

    def is_configured(self, config: Dict[str, Any] = None) -> bool:
        return bool(self._resolve_url(config))

    def _resolve_url(self, config: Dict[str, Any] = None, recipient: str = "") -> str:
        if recipient and recipient.startswith("http"):
            return recipient
        if config and config.get("webhook_url"):
            return str(config["webhook_url"]).strip()
        if self._webhook_url:
            return self._webhook_url.strip()
        return os.getenv("SLACK_WEBHOOK_URL", "").strip()

    def _post_message(self, payload: Dict[str, Any], recipient: str = "", config: Dict[str, Any] = None) -> bool:
        self.last_error = ""
        url = self._resolve_url(config, recipient)
        if not url:
            self.last_error = "Slack webhook URL is not configured"
            return False
        try:
            resp = requests.post(url, json=payload, timeout=self._timeout)
            if resp.status_code >= 400:
                self.last_error = f"Slack webhook returned HTTP {resp.status_code}"
                logger.warning("Slack notification failed: %s", self.last_error)
                return False
            return True
        except Exception as exc:
            self.last_error = str(exc)
            logger.warning("Slack notification error: %s", exc)
            return False

    def send_incident_notification(self, incident: Any, recipient: str = "", config: Dict[str, Any] = None) -> bool:
        data = _incident_to_dict(incident)
        sev = str(data.get("severity", "medium")).upper()
        inc_id = data.get("incident_id", "unknown")
        summary = data.get("summary", "Incident created")
        repo = data.get("repository") or "N/A"
        env = data.get("environment") or "N/A"
        payload = {
            "text": f"[{sev}] Incident {inc_id}: {summary}",
            "attachments": [
                {
                    "color": "#ef4444" if sev in ("CRITICAL", "HIGH") else "#f59e0b",
                    "title": f"{inc_id} — {summary}",
                    "fields": [
                        {"title": "Severity", "value": sev, "short": True},
                        {"title": "Status", "value": data.get("status", "open"), "short": True},
                        {"title": "Repository", "value": repo, "short": True},
                        {"title": "Environment", "value": env, "short": True},
                    ],
                }
            ],
        }
        return self._post_message(payload, recipient=recipient, config=config)

    def send_severity_alert(
        self, incident: Any, severity: str, recipient: str = "", config: Dict[str, Any] = None
    ) -> bool:
        data = _incident_to_dict(incident)
        data["severity"] = severity
        return self.send_incident_notification(data, recipient=recipient, config=config)

    def send_resolution_notification(self, incident: Any, recipient: str = "", config: Dict[str, Any] = None) -> bool:
        data = _incident_to_dict(incident)
        inc_id = data.get("incident_id", "unknown")
        summary = data.get("summary", "Incident resolved")
        payload = {
            "text": f"[RESOLVED] Incident {inc_id}: {summary}",
            "attachments": [
                {
                    "color": "#22c55e",
                    "title": f"Resolved: {inc_id} — {summary}",
                    "fields": [
                        {"title": "Severity", "value": str(data.get("severity", "medium")).upper(), "short": True},
                        {"title": "Status", "value": "resolved", "short": True},
                    ],
                }
            ],
        }
        return self._post_message(payload, recipient=recipient, config=config)

    def send_bulk_notification(
        self, incident: Any, recipients: List[str]
    ) -> Dict[str, bool]:
        if not recipients:
            return {"default": self.send_incident_notification(incident, "")}
        return {r: self.send_incident_notification(incident, r) for r in recipients}


class WebhookNotificationProvider(NotificationProvider):
    """Generic HTTP JSON webhook notification provider."""

    def __init__(self, webhook_url: str = "", secret: str = "", timeout: int = 10):
        self._webhook_url = webhook_url
        self._secret = secret
        self._timeout = timeout
        self.last_error = ""

    def get_provider_name(self) -> str:
        return "webhook"

    def is_configured(self, config: Dict[str, Any] = None) -> bool:
        return bool(self._resolve_url(config))

    def _resolve_url(self, config: Dict[str, Any] = None, recipient: str = "") -> str:
        if recipient and recipient.startswith("http"):
            return recipient
        if config and config.get("webhook_url"):
            return str(config["webhook_url"]).strip()
        if self._webhook_url:
            return self._webhook_url.strip()
        return os.getenv("NOTIFICATION_WEBHOOK_URL", "").strip()

    def _resolve_secret(self, config: Dict[str, Any] = None) -> str:
        if config and config.get("secret"):
            return str(config["secret"]).strip()
        if self._secret:
            return self._secret.strip()
        return os.getenv("NOTIFICATION_WEBHOOK_SECRET", "").strip()

    def _send_event(self, event_name: str, incident: Any, recipient: str = "", config: Dict[str, Any] = None) -> bool:
        self.last_error = ""
        url = self._resolve_url(config, recipient)
        if not url:
            self.last_error = "Webhook URL is not configured"
            return False
        data = _incident_to_dict(incident)
        created_val = data.get("created_at")
        ts = created_val if isinstance(created_val, str) else (to_iso(created_val) if created_val else "")
        payload = {
            "event": event_name,
            "incident_id": data.get("incident_id", ""),
            "severity": data.get("severity", "medium"),
            "status": data.get("status", ""),
            "summary": data.get("summary", ""),
            "repository": data.get("repository", ""),
            "environment": data.get("environment", ""),
            "timestamp": ts,
            "incident": data,
        }
        headers = {"Content-Type": "application/json"}
        secret = self._resolve_secret(config)
        if secret:
            headers["X-DevFlow-Notification-Secret"] = secret
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=self._timeout)
            if resp.status_code >= 400:
                self.last_error = f"Webhook returned HTTP {resp.status_code}"
                logger.warning("Webhook notification failed: %s", self.last_error)
                return False
            return True
        except Exception as exc:
            self.last_error = str(exc)
            logger.warning("Webhook notification error: %s", exc)
            return False

    def send_incident_notification(self, incident: Any, recipient: str = "", config: Dict[str, Any] = None) -> bool:
        return self._send_event("incident.created", incident, recipient=recipient, config=config)

    def send_severity_alert(
        self, incident: Any, severity: str, recipient: str = "", config: Dict[str, Any] = None
    ) -> bool:
        data = _incident_to_dict(incident)
        data["severity"] = severity
        return self._send_event("incident.severity_alert", data, recipient=recipient, config=config)

    def send_resolution_notification(self, incident: Any, recipient: str = "", config: Dict[str, Any] = None) -> bool:
        return self._send_event("incident.resolved", incident, recipient=recipient, config=config)

    def send_bulk_notification(
        self, incident: Any, recipients: List[str]
    ) -> Dict[str, bool]:
        if not recipients:
            return {"default": self.send_incident_notification(incident, "")}
        return {r: self.send_incident_notification(incident, r) for r in recipients}


class SMTPNotificationProvider(NotificationProvider):
    """Email notification provider over SMTP."""

    def __init__(self, timeout: int = 10):
        self._timeout = timeout
        self.last_error = ""

    def get_provider_name(self) -> str:
        return "smtp"

    def _resolve_settings(self, config: Dict[str, Any] = None, recipient: str = "") -> Dict[str, Any]:
        cfg = config or {}
        server = (cfg.get("smtp_server") or os.getenv("SMTP_SERVER", "") or os.getenv("SMTP_HOST", "")).strip()
        port_raw = cfg.get("smtp_port") or os.getenv("SMTP_PORT", "587")
        try:
            port = int(port_raw)
        except (TypeError, ValueError):
            port = 587
        username = (cfg.get("smtp_username") or os.getenv("SMTP_USERNAME", "")).strip()
        password = (cfg.get("smtp_password") or os.getenv("SMTP_PASSWORD", "")).strip()
        sender = (cfg.get("smtp_from") or os.getenv("SMTP_FROM", "") or username or "devflow@localhost").strip()
        to_addr = (recipient or cfg.get("recipient") or os.getenv("NOTIFICATION_EMAIL_TO", "")).strip()
        return {
            "server": server,
            "port": port,
            "username": username,
            "password": password,
            "sender": sender,
            "recipient": to_addr,
        }

    def is_configured(self, config: Dict[str, Any] = None) -> bool:
        s = self._resolve_settings(config)
        return bool(s["server"] and s["recipient"])

    def _send_email(self, subject: str, body: str, recipient: str = "", config: Dict[str, Any] = None) -> bool:
        self.last_error = ""
        s = self._resolve_settings(config, recipient)
        if not s["server"]:
            self.last_error = "SMTP_SERVER is not configured"
            return False
        if not s["recipient"]:
            self.last_error = "Email recipient is not configured"
            return False
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = s["sender"]
        msg["To"] = s["recipient"]
        msg.set_content(body)
        try:
            with smtplib.SMTP(s["server"], s["port"], timeout=self._timeout) as client:
                if s["port"] == 587:
                    client.starttls()
                if s["username"] and s["password"]:
                    client.login(s["username"], s["password"])
                client.send_message(msg)
            return True
        except Exception as exc:
            self.last_error = str(exc)
            logger.warning("SMTP notification error: %s", exc)
            return False

    def send_incident_notification(self, incident: Any, recipient: str = "", config: Dict[str, Any] = None) -> bool:
        data = _incident_to_dict(incident)
        inc_id = data.get("incident_id", "unknown")
        sev = str(data.get("severity", "medium")).upper()
        summary = data.get("summary", "Incident created")
        subject = f"[DevFlow][{sev}] Incident {inc_id}: {summary}"
        body = (
            f"Incident ID: {inc_id}\n"
            f"Severity: {sev}\n"
            f"Status: {data.get('status', 'open')}\n"
            f"Repository: {data.get('repository') or 'N/A'}\n"
            f"Environment: {data.get('environment') or 'N/A'}\n"
            f"Summary: {summary}\n"
        )
        return self._send_email(subject, body, recipient=recipient, config=config)

    def send_severity_alert(
        self, incident: Any, severity: str, recipient: str = "", config: Dict[str, Any] = None
    ) -> bool:
        data = _incident_to_dict(incident)
        data["severity"] = severity
        return self.send_incident_notification(data, recipient=recipient, config=config)

    def send_resolution_notification(self, incident: Any, recipient: str = "", config: Dict[str, Any] = None) -> bool:
        data = _incident_to_dict(incident)
        inc_id = data.get("incident_id", "unknown")
        summary = data.get("summary", "Incident resolved")
        subject = f"[DevFlow][RESOLVED] Incident {inc_id}: {summary}"
        body = (
            f"Incident {inc_id} has been resolved.\n"
            f"Summary: {summary}\n"
            f"Severity: {str(data.get('severity', 'medium')).upper()}\n"
        )
        return self._send_email(subject, body, recipient=recipient, config=config)

    def send_bulk_notification(
        self, incident: Any, recipients: List[str]
    ) -> Dict[str, bool]:
        if not recipients:
            return {"default": self.send_incident_notification(incident, "")}
        return {r: self.send_incident_notification(incident, r) for r in recipients}
