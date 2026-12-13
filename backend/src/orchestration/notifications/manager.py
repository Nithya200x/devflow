import json
import logging
import os
from typing import Any, Dict, List, Optional

from extensions import db
from models import NotificationDeliveryLog, NotificationProviderConfig
from orchestration.interfaces.notification_interface import NotificationService
from orchestration.notifications.providers import (
    SlackNotificationProvider,
    WebhookNotificationProvider,
    SMTPNotificationProvider,
)
from utils.time import to_iso

logger = logging.getLogger(__name__)

SEVERITY_RANK = {
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}

PROVIDER_METADATA = {
    "slack": {"label": "Slack Incoming Webhook", "fields": ["webhook_url"]},
    "webhook": {"label": "Generic JSON Webhook", "fields": ["webhook_url"]},
    "smtp": {"label": "Email (SMTP)", "fields": ["recipient"]},
}


def _severity_rank(sev: str) -> int:
    return SEVERITY_RANK.get(str(sev or "medium").lower(), 2)


def _default_min_severity() -> str:
    val = os.getenv("NOTIFICATION_MIN_SEVERITY", "medium").lower().strip()
    return val if val in SEVERITY_RANK else "medium"


def _mask_url(url: str) -> str:
    if not url:
        return ""
    if len(url) <= 24:
        return "••••••"
    return f"{url[:20]}…{url[-6:]}"


def register_default_providers(notification_service: NotificationService) -> None:
    """Register built-in notification providers if not already present."""
    for provider in (
        SlackNotificationProvider(),
        WebhookNotificationProvider(),
        SMTPNotificationProvider(),
    ):
        if notification_service.get_provider(provider.get_provider_name()) is None:
            notification_service.register_provider(provider)


def _load_db_configs() -> Dict[str, NotificationProviderConfig]:
    try:
        rows = NotificationProviderConfig.query.all()
        return {r.provider_name: r for r in rows}
    except Exception:
        return {}


def _provider_config_dict(row: Optional[NotificationProviderConfig]) -> Dict[str, Any]:
    if not row or not row.config_json:
        return {}
    try:
        parsed = json.loads(row.config_json)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _is_provider_configured(provider: Any, cfg: Dict[str, Any]) -> bool:
    if hasattr(provider, "is_configured"):
        return bool(provider.is_configured(cfg))
    return False


def get_provider_configs(notification_service: NotificationService) -> List[Dict[str, Any]]:
    """Return merged DB + env configuration state for all registered providers."""
    register_default_providers(notification_service)
    db_rows = _load_db_configs()
    default_sev = _default_min_severity()
    result = []

    for name in notification_service.list_providers():
        provider = notification_service.get_provider(name)
        row = db_rows.get(name)
        cfg = _provider_config_dict(row)
        configured = _is_provider_configured(provider, cfg)
        env_configured = _is_provider_configured(provider, {})
        enabled = bool(row.enabled) if row is not None else env_configured
        min_sev = row.min_severity if (row and row.min_severity) else default_sev
        meta = PROVIDER_METADATA.get(name, {"label": name.title(), "fields": []})

        safe_cfg = {}
        if "webhook_url" in meta["fields"]:
            raw_url = cfg.get("webhook_url", "")
            safe_cfg["has_webhook_url"] = bool(raw_url)
            safe_cfg["webhook_url_preview"] = _mask_url(raw_url)
        if "recipient" in meta["fields"]:
            safe_cfg["recipient"] = cfg.get("recipient") or os.getenv("NOTIFICATION_EMAIL_TO", "")

        result.append({
            "provider_name": name,
            "label": meta["label"],
            "enabled": enabled,
            "configured": configured,
            "env_configured": env_configured,
            "min_severity": min_sev,
            "config": safe_cfg,
            "updated_at": to_iso(row.updated_at) if row and row.updated_at else None,
        })
    return result


def update_provider_config(
    notification_service: NotificationService,
    provider_name: str,
    enabled: Optional[bool] = None,
    min_severity: Optional[str] = None,
    config_updates: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Create or update DB configuration for a registered provider."""
    register_default_providers(notification_service)
    provider = notification_service.get_provider(provider_name)
    if provider is None:
        return None

    row = NotificationProviderConfig.query.filter_by(provider_name=provider_name).first()
    if row is None:
        env_configured = _is_provider_configured(provider, {})
        row = NotificationProviderConfig(
            provider_name=provider_name,
            enabled=env_configured,
            min_severity=_default_min_severity(),
            config_json="{}",
        )
        db.session.add(row)

    cfg = _provider_config_dict(row)
    if config_updates:
        for k, v in config_updates.items():
            if v is None:
                continue
            if isinstance(v, str) and v.strip() == "":
                cfg.pop(k, None)
            else:
                cfg[k] = v.strip() if isinstance(v, str) else v
        row.config_json = json.dumps(cfg)

    if enabled is not None:
        row.enabled = bool(enabled)
    if min_severity is not None and min_severity.lower() in SEVERITY_RANK:
        row.min_severity = min_severity.lower()

    db.session.commit()

    for item in get_provider_configs(notification_service):
        if item["provider_name"] == provider_name:
            return item
    return None


def _record_delivery(
    provider_name: str,
    event_type: str,
    incident_id: str,
    severity: str,
    recipient: str,
    status: str,
    error_message: str = "",
    payload_summary: str = "",
) -> Dict[str, Any]:
    try:
        log = NotificationDeliveryLog(
            provider_name=provider_name,
            event_type=event_type,
            incident_id=incident_id or None,
            severity=severity or "",
            recipient=recipient or "",
            status=status,
            error_message=error_message or "",
            payload_summary=(payload_summary or "")[:500],
        )
        db.session.add(log)
        db.session.commit()
        return _log_to_dict(log)
    except Exception:
        db.session.rollback()
        logger.exception("Failed to record notification delivery log")
        return {
            "provider_name": provider_name,
            "event_type": event_type,
            "incident_id": incident_id,
            "severity": severity,
            "status": status,
            "error_message": error_message,
            "payload_summary": payload_summary,
        }


def _log_to_dict(log: NotificationDeliveryLog) -> Dict[str, Any]:
    return {
        "id": log.id,
        "provider_name": log.provider_name,
        "event_type": log.event_type,
        "incident_id": log.incident_id,
        "severity": log.severity,
        "recipient": log.recipient,
        "status": log.status,
        "error_message": log.error_message,
        "payload_summary": log.payload_summary,
        "created_at": to_iso(log.created_at),
    }


def _dispatch_for_event(
    notification_service: NotificationService,
    incident: Any,
    event_type: str,
) -> List[Dict[str, Any]]:
    register_default_providers(notification_service)
    db_rows = _load_db_configs()
    default_sev = _default_min_severity()
    inc_id = getattr(incident, "incident_id", None) or (incident.get("incident_id", "") if isinstance(incident, dict) else "")
    sev = str(getattr(incident, "severity", None) or (incident.get("severity", "medium") if isinstance(incident, dict) else "medium")).lower()
    summary = getattr(incident, "summary", None) or (incident.get("summary", "") if isinstance(incident, dict) else "")

    results = []
    for name in notification_service.list_providers():
        provider = notification_service.get_provider(name)
        row = db_rows.get(name)
        cfg = _provider_config_dict(row)
        configured = _is_provider_configured(provider, cfg)
        enabled = bool(row.enabled) if row is not None else _is_provider_configured(provider, {})
        min_sev = row.min_severity if (row and row.min_severity) else default_sev

        if not enabled or not configured:
            continue

        if event_type == "incident_created" and _severity_rank(sev) < _severity_rank(min_sev):
            results.append(
                _record_delivery(
                    provider_name=name,
                    event_type=event_type,
                    incident_id=inc_id,
                    severity=sev,
                    recipient=cfg.get("recipient", ""),
                    status="skipped",
                    error_message=f"Severity '{sev}' below threshold '{min_sev}'",
                    payload_summary=summary,
                )
            )
            continue

        try:
            if event_type == "incident_resolved":
                ok = _call_provider(provider.send_resolution_notification, incident, cfg)
            else:
                ok = _call_provider(provider.send_incident_notification, incident, cfg)
            err = "" if ok else getattr(provider, "last_error", "Delivery failed")
            status = "sent" if ok else "failed"
        except Exception as exc:
            err = str(exc)
            status = "failed"

        results.append(
            _record_delivery(
                provider_name=name,
                event_type=event_type,
                incident_id=inc_id,
                severity=sev,
                recipient=cfg.get("recipient", ""),
                status=status,
                error_message=err,
                payload_summary=summary,
            )
        )
    return results


def _call_provider(fn, incident: Any, cfg: Dict[str, Any], recipient: str = "") -> bool:
    try:
        return bool(fn(incident, recipient=recipient, config=cfg))
    except TypeError:
        return bool(fn(incident, recipient))


def notify_incident_created(notification_service: NotificationService, incident: Any) -> List[Dict[str, Any]]:
    return _dispatch_for_event(notification_service, incident, "incident_created")


def notify_incident_resolved(notification_service: NotificationService, incident: Any) -> List[Dict[str, Any]]:
    return _dispatch_for_event(notification_service, incident, "incident_resolved")


def send_test_notification(
    notification_service: NotificationService,
    provider_name: Optional[str] = None,
    recipient: str = "",
) -> List[Dict[str, Any]]:
    register_default_providers(notification_service)
    db_rows = _load_db_configs()
    targets = [provider_name] if provider_name else notification_service.list_providers()
    sample_incident = {
        "incident_id": "INC-TEST-001",
        "summary": "DevFlow test notification — verify channel connectivity",
        "severity": "high",
        "status": "open",
        "repository": "devflow/demo",
        "environment": "staging",
    }
    results = []
    for name in targets:
        provider = notification_service.get_provider(name)
        if provider is None:
            continue
        row = db_rows.get(name)
        cfg = _provider_config_dict(row)
        configured = _is_provider_configured(provider, cfg) or bool(recipient)
        if not provider_name and not configured:
            continue
        try:
            ok = _call_provider(provider.send_incident_notification, sample_incident, cfg, recipient=recipient)
            err = "" if ok else getattr(provider, "last_error", "Delivery failed")
            status = "sent" if ok else "failed"
        except Exception as exc:
            err = str(exc)
            status = "failed"
        results.append(
            _record_delivery(
                provider_name=name,
                event_type="test",
                incident_id="INC-TEST-001",
                severity="high",
                recipient=recipient or cfg.get("recipient", ""),
                status=status,
                error_message=err,
                payload_summary=sample_incident["summary"],
            )
        )
    return results


def get_delivery_logs(limit: int = 50) -> List[Dict[str, Any]]:
    try:
        rows = (
            NotificationDeliveryLog.query
            .order_by(NotificationDeliveryLog.created_at.desc(), NotificationDeliveryLog.id.desc())
            .limit(max(1, min(int(limit), 200)))
            .all()
        )
        return [_log_to_dict(r) for r in rows]
    except Exception:
        return []
