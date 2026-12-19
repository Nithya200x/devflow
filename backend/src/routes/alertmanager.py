import hmac
import logging
import os
from datetime import datetime, timezone
from typing import Optional
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from schemas.validators import SilenceCreateSchema, load_or_errors
from services.alertmanager_service import AlertmanagerService
from utils.rbac import admin_required
from orchestration.events.event_types import (
    HighCPUDetected,
    HighMemoryDetected,
    HealthCheckFailed,
    OrchestrationEvent,
)
from models import Incident, db

logger = logging.getLogger(__name__)

alertmanager_bp = Blueprint("alertmanager", __name__)

_am = AlertmanagerService()


@alertmanager_bp.route("/health", methods=["GET"])
@jwt_required()
def health():
    result = _am.health_check()
    status = result.get("status", "unknown")
    logger.info("Alertmanager health endpoint: status=%s, environment=%s", status, result.get("environment"))
    return jsonify(result), 200


@alertmanager_bp.route("/alerts", methods=["GET"])
@jwt_required()
def get_alerts():
    silenced = request.args.get("silenced", "false").lower() == "true"
    inhibited = request.args.get("inhibited", "false").lower() == "true"
    alerts = _am.get_alerts(silenced=silenced, inhibited=inhibited)
    return jsonify({"alerts": alerts, "count": len(alerts)}), 200


@alertmanager_bp.route("/alerts/history", methods=["GET"])
@jwt_required()
def get_alert_history():
    limit = request.args.get("limit", 100, type=int)
    offset = request.args.get("offset", 0, type=int)
    result = _am.get_alert_history(limit=limit, offset=offset)
    return jsonify(result), 200


@alertmanager_bp.route("/alerts/stats", methods=["GET"])
@jwt_required()
def get_alert_stats():
    stats = _am.get_alert_stats()
    return jsonify(stats), 200


@alertmanager_bp.route("/alerts/<fingerprint>", methods=["GET"])
@jwt_required()
def get_alert_detail(fingerprint: str):
    detail = _am.get_alert_detail(fingerprint)
    if not detail:
        return jsonify({"msg": "Alert not found"}), 404
    return jsonify(detail), 200


@alertmanager_bp.route("/silences", methods=["GET", "POST"])
@jwt_required()
def handle_silences():
    if request.method == "GET":
        silences = _am.get_silences()
        return jsonify({"silences": silences, "count": len(silences)}), 200
    elif request.method == "POST":
        data = request.get_json()
        cleaned, errors = load_or_errors(SilenceCreateSchema(), data)
        if errors:
            return jsonify({"msg": "Validation failed", "errors": errors}), 400
        result = _am.create_silence(
            matchers=cleaned["matchers"],
            duration=cleaned["duration"],
            comment=cleaned["comment"],
            created_by=cleaned["created_by"],
        )
        if not result:
            return jsonify({"msg": "Failed to create silence. Check Alertmanager connection."}), 502
        return jsonify(result), 201


@alertmanager_bp.route("/silences/<silence_id>", methods=["DELETE"])
@jwt_required()
@admin_required
def expire_silence(silence_id: str):
    ok = _am.expire_silence(silence_id)
    if not ok:
        return jsonify({"msg": "Failed to expire silence"}), 502
    return jsonify({"msg": "Silence expired"}), 200


@alertmanager_bp.route("/notifications", methods=["GET"])
@jwt_required()
def get_notification_config():
    config = _am.get_notification_config()
    return jsonify(config), 200


@alertmanager_bp.route("/webhook", methods=["POST"])
def webhook():
    # Shared-secret verification. The secret is sent either as
    # X-DevFlow-Webhook-Secret header or as ?secret= query parameter
    # (Alertmanager webhook_configs reliably support URL query params).
    expected = os.getenv("ALERTMANAGER_WEBHOOK_SECRET", "")
    provided = request.headers.get("X-DevFlow-Webhook-Secret") or request.args.get("secret", "")
    if expected:
        if not provided or not hmac.compare_digest(str(provided), expected):
            logger.warning("Alertmanager webhook rejected: missing or invalid secret")
            return jsonify({"msg": "Invalid webhook secret"}), 401
    else:
        logger.warning(
            "ALERTMANAGER_WEBHOOK_SECRET is not set - accepting unauthenticated "
            "webhook (development only; set the env var for production)"
        )

    payload = request.get_json()
    if not payload:
        return jsonify({"msg": "Invalid payload"}), 400

    processed = _am.process_webhook(payload)
    logger.info(f"Alertmanager webhook received: {len(processed)} alerts")

    # Process each alert for incident creation
    incidents_created = 0
    incidents_resolved = 0

    for alert in processed:
        # Handle incident creation/resolution
        result = _handle_alert_incident(alert)
        if result == "created":
            incidents_created += 1
        elif result == "resolved":
            incidents_resolved += 1

        # Also process through orchestration engine for correlation
        event = _map_alert_to_event(alert)
        if event:
            try:
                from routes.orchestration import _service
                _service.process_event(event)
            except Exception as e:
                logger.warning(f"Failed to process alert event: {e}")

    from services.repository_health_service import get_health_service
    get_health_service().invalidate()

    return jsonify({
        "received": len(processed),
        "incidents_created": incidents_created,
        "incidents_resolved": incidents_resolved,
        "status": "ok"
    }), 200


def _handle_alert_incident(alert: dict) -> str:
    """
    Create or resolve incident based on alert status.
    Returns: "created", "resolved", or "ignored"
    """
    from app import create_app
    app = create_app(testing=False)
    with app.app_context():
        fingerprint = alert.get("fingerprint", "")
        status = alert.get("status", "firing")
        alertname = alert.get("alertname", "")
        severity = alert.get("severity", "info")
        namespace = alert.get("namespace", "")
        pod = alert.get("pod", "")
        instance = alert.get("instance", "")
        summary = alert.get("summary", "")

        if not fingerprint:
            return "ignored"

        # Check for existing incident with this fingerprint
        existing = Incident.query.filter_by(
            incident_id=f"AM-{fingerprint}"
        ).first()

        if status == "firing":
            if existing:
                # Update existing incident if it was resolved
                if existing.status == "resolved":
                    existing.status = "open"
                    existing.resolved_at = None
                    existing.resolution_reason = ""
                    db.session.commit()
                    logger.info(f"Re-opened incident for alert {alertname} (fingerprint: {fingerprint})")
                    return "created"
                return "ignored"

            # Create new incident
            category = _alertname_to_category(alertname)
            repo = _infer_repository(namespace, pod, instance)

            incident = Incident(
                incident_id=f"AM-{fingerprint}",
                summary=summary or f"Alert: {alertname}",
                severity=severity,
                category=category,
                repository=repo,
                status="open",
                source="alertmanager",
                evidence_json=None,
                timeline_json=None,
                created_at=datetime.now(timezone.utc),
            )
            db.session.add(incident)
            db.session.commit()
            logger.info(f"Created incident {incident.incident_id} for alert {alertname}")
            return "created"

        elif status == "resolved":
            if existing and existing.status != "resolved":
                existing.status = "resolved"
                existing.resolved_at = datetime.now(timezone.utc)
                existing.resolution_reason = "Alert resolved via Alertmanager"
                db.session.commit()
                logger.info(f"Resolved incident {existing.incident_id} for alert {alertname}")
                return "resolved"
            return "ignored"

        return "ignored"


def _alertname_to_category(alertname: str) -> str:
    """Map alert name to incident category."""
    alert_lower = alertname.lower()
    if "cpu" in alert_lower:
        return "performance"
    elif "memory" in alert_lower:
        return "performance"
    elif "latency" in alert_lower:
        return "performance"
    elif any(k in alert_lower for k in ("down", "unavailable", "unreachable")):
        return "availability"
    elif "disk" in alert_lower:
        return "infrastructure"
    elif "error" in alert_lower:
        return "application"
    return "alertmanager"


def _infer_repository(namespace: str, pod: str, instance: str) -> str:
    """Try to infer repository from alert labels."""
    # Check if namespace matches a known project pattern
    for part in [namespace, pod, instance]:
        if part and "/" in part:
            return part.split("/")[-1]
        if part and "-" in part and len(part) > 3:
            # Could be a deployment name like "myapp-prod"
            return part
    return "unknown"


def _map_alert_to_event(alert: dict) -> Optional[OrchestrationEvent]:
    if alert.get("status") != "firing":
        return None
    alertname = alert.get("alertname", "")
    severity = alert.get("severity", "info")
    namespace = alert.get("namespace", "")
    pod = alert.get("pod", "")
    instance = alert.get("instance", "")
    summary = alert.get("summary", "")
    metadata = {
        "alertname": alertname,
        "severity": severity,
        "namespace": namespace,
        "pod": pod,
        "instance": instance,
        "summary": summary,
        "source": "alertmanager",
        "status": alert.get("status", "firing"),
        "fingerprint": alert.get("fingerprint", ""),
    }

    alert_lower = alertname.lower()
    if "cpu" in alert_lower and ("high" in alert_lower or "usage" in alert_lower):
        return HighCPUDetected(pod_name=pod, namespace=namespace, metadata=metadata)
    elif "memory" in alert_lower and ("high" in alert_lower or "usage" in alert_lower):
        return HighMemoryDetected(pod_name=pod, namespace=namespace, metadata=metadata)
    elif any(k in alert_lower for k in ("down", "unavailable", "unreachable")):
        return HealthCheckFailed(
            pod_name=pod or instance,
            namespace=namespace,
            check_type="service_health",
            reason=f"ApplicationDown: {alertname}",
            metadata=metadata,
        )
    elif "disk" in alert_lower and "pressure" in alert_lower:
        return HealthCheckFailed(
            pod_name=pod or instance,
            namespace=namespace,
            check_type="disk_pressure",
            reason=f"DiskPressure: {alertname}",
            metadata=metadata,
        )
    elif "latency" in alert_lower:
        return HealthCheckFailed(
            pod_name=pod or instance,
            namespace=namespace,
            check_type="network_latency",
            reason=f"NetworkLatency: {alertname}",
            metadata=metadata,
        )
    else:
        return HealthCheckFailed(
            pod_name=pod or instance,
            namespace=namespace,
            check_type="alertmanager",
            reason=f"Alert: {alertname}",
            metadata=metadata,
        )
