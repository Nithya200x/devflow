import datetime
import logging
import os
import time
from typing import Any, Dict, List, Optional
import requests

logger = logging.getLogger(__name__)


class AlertmanagerServiceError(Exception):
    pass


class AlertmanagerService:
    def __init__(self):
        self._base_url = os.getenv("ALERTMANAGER_URL", "").rstrip("/")
        self._grafana_url = os.getenv("GRAFANA_URL", "").rstrip("/")
        self._grafana_api_key = os.getenv("GRAFANA_API_KEY", "")
        self._grafana_user = os.getenv("GRAFANA_USER")
        self._grafana_pass = os.getenv("GRAFANA_PASSWORD")
        self._provider = os.getenv("ALERTMANAGER_PROVIDER", "").lower()  # "grafana" or "standalone"
        self._connected = False
        self._session: Optional[requests.Session] = None
        self._seen_fingerprints: set = set()
        self._max_seen = 10000
        self._alert_history: List[Dict[str, Any]] = []
        self._max_history = 500
        self._use_grafana_am = self._detect_grafana_alertmanager()

    def _detect_grafana_alertmanager(self) -> bool:
        """Detect if we should use Grafana Cloud Alertmanager."""
        # Explicit provider setting takes precedence
        if self._provider == "grafana":
            return True
        if self._provider == "standalone":
            return False
        # Auto-detect: if GRAFANA_URL is set and ALERTMANAGER_URL is not explicitly set (or points to Grafana)
        if self._grafana_url and (not self._base_url or "grafana" in self._base_url.lower()):
            return True
        return False

    def _get_am_base_url(self) -> str:
        """Get the Alertmanager base URL based on provider."""
        if self._use_grafana_am and self._grafana_url:
            # Grafana Cloud Alertmanager endpoint
            return f"{self._grafana_url}/api/alertmanager/grafana"
        return self._base_url

    def _configure_session(self, session: requests.Session):
        """Configure session with appropriate authentication."""
        session.headers.update({"Accept": "application/json"})
        if self._use_grafana_am:
            if self._grafana_api_key:
                session.headers.update({"Authorization": f"Bearer {self._grafana_api_key}"})
            elif self._grafana_user and self._grafana_pass:
                from requests.auth import HTTPBasicAuth
                session.auth = HTTPBasicAuth(self._grafana_user, self._grafana_pass)

    def connect(self) -> bool:
        am_url = self._get_am_base_url()
        if not am_url:
            logger.warning("No Alertmanager URL configured (set ALERTMANAGER_URL or GRAFANA_URL)")
            self._connected = False
            return False
        try:
            self._session = requests.Session()
            self._configure_session(self._session)

            resp = self._session.get(f"{am_url}/api/v2/status", timeout=10)
            if resp.status_code == 200:
                self._connected = True
                logger.info(f"Alertmanager connected ({'Grafana Cloud' if self._use_grafana_am else 'standalone'}): {am_url}")
                return True
            logger.warning(f"Alertmanager status check failed: HTTP {resp.status_code}")
            self._connected = False
            return False
        except requests.RequestException as e:
            self._connected = False
            logger.info("Alertmanager connection failed: %s", e)
            return False

    @property
    def connected(self) -> bool:
        return self._connected

    def _ensure_connected(self):
        if not self._connected or not self._session:
            self.connect()

    def health_check(self) -> Dict[str, Any]:
        from utils.environment import make_service_status, get_environment_display
        am_url = self._get_am_base_url()
        if not am_url:
            logger.info("Alertmanager health: no URL configured, returning NOT_CONFIGURED")
            base = make_service_status(False, "Alertmanager", status_override="not_configured")
            base.update({"connected": False, "latency_ms": 0, "provider": "none"})
            return base
        try:
            start = time.time()
            # Create a temporary session for health check
            session = requests.Session()
            self._configure_session(session)
            resp = session.get(f"{am_url}/api/v2/status", timeout=5)
            elapsed = (time.time() - start) * 1000
            if resp.status_code == 200:
                logger.info("Alertmanager health: connected, environment=%s", get_environment_display())
                base = make_service_status(True, "Alertmanager")
                base.update({
                    "connected": True,
                    "latency_ms": round(elapsed, 2),
                    "provider": "grafana_cloud" if self._use_grafana_am else "standalone"
                })
                return base
            logger.info("Alertmanager health: HTTP %s, environment=%s", resp.status_code, get_environment_display())
            base = make_service_status(False, "Alertmanager", error=f"HTTP {resp.status_code}")
            base.update({"connected": False, "latency_ms": round(elapsed, 2), "provider": "grafana_cloud" if self._use_grafana_am else "standalone"})
            return base
        except requests.RequestException as e:
            logger.info("Alertmanager health: error='%s', environment=%s", e, get_environment_display())
            base = make_service_status(False, "Alertmanager", error=str(e))
            base.update({"connected": False, "latency_ms": 0, "provider": "grafana_cloud" if self._use_grafana_am else "standalone"})
            return base

    def get_alerts(self, silenced: bool = False, inhibited: bool = False) -> List[Dict[str, Any]]:
        self._ensure_connected()
        if not self._connected or not self._session:
            return []
        try:
            params = {}
            if silenced:
                params["silenced"] = "true"
            if inhibited:
                params["inhibited"] = "true"
            am_url = self._get_am_base_url()
            resp = self._session.get(f"{am_url}/api/v2/alerts", params=params, timeout=10)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.warning(f"Failed to get alerts: {e}")
            return []

    def get_alert_groups(self) -> List[Dict[str, Any]]:
        self._ensure_connected()
        if not self._connected or not self._session:
            return []
        try:
            am_url = self._get_am_base_url()
            resp = self._session.get(f"{am_url}/api/v2/alerts/groups", timeout=10)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.warning(f"Failed to get alert groups: {e}")
            return []

    def get_silences(self) -> List[Dict[str, Any]]:
        self._ensure_connected()
        if not self._connected or not self._session:
            return []
        try:
            am_url = self._get_am_base_url()
            resp = self._session.get(f"{am_url}/api/v2/silences", timeout=10)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.warning(f"Failed to get silences: {e}")
            return []

    def process_webhook(self, payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        alerts = payload.get("alerts", [])
        processed = []
        for alert in alerts:
            labels = alert.get("labels", {})
            annotations = alert.get("annotations", {})
            status = alert.get("status", "firing")
            fingerprint = alert.get("fingerprint", "")
            alertname = labels.get("alertname", "")
            severity = labels.get("severity", "info")

            if status == "firing" and fingerprint:
                if fingerprint in self._seen_fingerprints:
                    logger.debug("Skipping duplicate alert: %s (%s)", alertname, fingerprint)
                    continue
                self._seen_fingerprints.add(fingerprint)
                if len(self._seen_fingerprints) > self._max_seen:
                    self._seen_fingerprints = set(list(self._seen_fingerprints)[-self._max_seen // 2:])

            entry = {
                "fingerprint": fingerprint,
                "status": status,
                "alertname": alertname,
                "severity": severity,
                "instance": labels.get("instance", ""),
                "job": labels.get("job", ""),
                "namespace": labels.get("namespace", ""),
                "pod": labels.get("pod", ""),
                "deployment": labels.get("deployment", ""),
                "container": labels.get("container", ""),
                "summary": annotations.get("summary", ""),
                "description": annotations.get("description", ""),
                "runbook_url": annotations.get("runbook_url", ""),
                "starts_at": alert.get("startsAt", ""),
                "ends_at": alert.get("endsAt", ""),
                "generator_url": alert.get("generatorURL", ""),
            }
            processed.append(entry)

            self._alert_history.append({
                **entry,
                "received_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            })
            if len(self._alert_history) > self._max_history:
                self._alert_history = self._alert_history[-self._max_history:]

        return processed

    def get_alert_history(self, limit: int = 100, offset: int = 0) -> Dict[str, Any]:
        total = len(self._alert_history)
        entries = list(reversed(self._alert_history))
        page = entries[offset:offset + limit]
        return {
            "alerts": page,
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    def get_alert_stats(self) -> Dict[str, Any]:
        total = len(self._alert_history)
        firing = sum(1 for a in self._alert_history if a["status"] == "firing")
        resolved = sum(1 for a in self._alert_history if a["status"] == "resolved")
        by_severity: Dict[str, int] = {}
        by_alertname: Dict[str, int] = {}
        for a in self._alert_history:
            sev = a.get("severity", "unknown")
            by_severity[sev] = by_severity.get(sev, 0) + 1
            name = a.get("alertname", "unknown")
            by_alertname[name] = by_alertname.get(name, 0) + 1
        top_alerts = sorted(by_alertname.items(), key=lambda x: -x[1])[:10]
        return {
            "total_alerts": total,
            "firing": firing,
            "resolved": resolved,
            "by_severity": by_severity,
            "top_alerts": [{"name": k, "count": v} for k, v in top_alerts],
        }

    def get_alert_detail(self, fingerprint: str) -> Optional[Dict[str, Any]]:
        for a in self._alert_history:
            if a["fingerprint"] == fingerprint:
                return a
        return None

    def create_silence(self, matchers: List[Dict[str, str]], duration: str = "1h", comment: str = "", created_by: str = "devflow") -> Optional[Dict[str, Any]]:
        self._ensure_connected()
        if not self._connected or not self._session:
            return None
        try:
            payload = {
                "matchers": matchers,
                "starts_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "ends_at": (datetime.datetime.now(datetime.timezone.utc) + self._parse_duration(duration)).isoformat(),
                "comment": comment or f"Created by {created_by}",
                "created_by": created_by,
            }
            am_url = self._get_am_base_url()
            resp = self._session.post(f"{am_url}/api/v2/silences", json=payload, timeout=10)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.warning(f"Failed to create silence: {e}")
            return None

    def expire_silence(self, silence_id: str) -> bool:
        self._ensure_connected()
        if not self._connected or not self._session:
            return False
        try:
            am_url = self._get_am_base_url()
            resp = self._session.delete(f"{am_url}/api/v2/silence/{silence_id}", timeout=10)
            resp.raise_for_status()
            return True
        except requests.RequestException as e:
            logger.warning(f"Failed to expire silence {silence_id}: {e}")
            return False

    def get_notification_config(self) -> Dict[str, Any]:
        receivers = []
        raw_receivers = os.getenv("ALERTMANAGER_RECEIVERS", "")
        if raw_receivers:
            for r in raw_receivers.split(","):
                r = r.strip()
                if r:
                    receivers.append(r)
        smtp_host = os.getenv("SMTP_SERVER") or os.getenv("SMTP_HOST", "")
        smtp_from = os.getenv("SMTP_FROM") or os.getenv("SMTP_USERNAME", "")
        return {
            "webhook_url": os.getenv("SLACK_WEBHOOK_URL", "") or "",
            "slack_enabled": bool(os.getenv("SLACK_WEBHOOK_URL")),
            "smtp_enabled": bool(smtp_host and smtp_from),
            "smtp_host": smtp_host,
            "smtp_from": smtp_from,
            "receivers": receivers,
            "configured": bool(os.getenv("SLACK_WEBHOOK_URL") or (smtp_host and smtp_from)),
        }

    @staticmethod
    def _parse_duration(duration_str: str) -> datetime.timedelta:
        import re
        m = re.match(r"^(\d+)([smhd])$", duration_str.strip())
        if not m:
            return datetime.timedelta(hours=1)
        val = int(m.group(1))
        unit = m.group(2)
        if unit == "s":
            return datetime.timedelta(seconds=val)
        elif unit == "m":
            return datetime.timedelta(minutes=val)
        elif unit == "h":
            return datetime.timedelta(hours=val)
        elif unit == "d":
            return datetime.timedelta(days=val)
        return datetime.timedelta(hours=1)
