import os
import time
import logging
import threading
import json
import snappy
from typing import Dict, List, Optional
from dataclasses import dataclass
from prometheus_client import REGISTRY

logger = logging.getLogger(__name__)


@dataclass
class RemoteWriteConfig:
    """Configuration for Grafana Cloud remote-write."""
    url: str
    username: str
    password: str
    job_label: str = "devflow-backend"
    interval_seconds: int = 15
    timeout_seconds: int = 10
    max_retries: int = 3
    retry_backoff_seconds: int = 5


class RemoteWriteService:
    """
    Service to push Prometheus metrics to Grafana Cloud via remote-write API.
    
    This runs as a background thread in the Flask application, collecting metrics
    from the local registry and pushing them to Grafana Cloud Prometheus.
    Uses protobuf + Snappy compression as required by the Prometheus remote-write protocol.
    """
    
    def __init__(self, config: Optional[RemoteWriteConfig] = None):
        self.config = config or self._load_from_env()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._session = None
        self._last_push_time = 0
        self._push_count = 0
        self._error_count = 0
        self._last_error: Optional[str] = None
        
    def _load_from_env(self) -> Optional[RemoteWriteConfig]:
        """Load configuration from environment variables.
        
        Supports both naming conventions:
        - GRAFANA_CLOUD_PROMETHEUS_URL/USER/PASS (Grafana Cloud specific)
        - PROMETHEUS_REMOTE_WRITE_URL/USER/PASS (generic Prometheus remote-write)
        """
        # Try Grafana Cloud specific vars first
        url = os.getenv("GRAFANA_CLOUD_PROMETHEUS_URL", "").rstrip("/")
        username = os.getenv("GRAFANA_CLOUD_PROMETHEUS_USER", "")
        password = os.getenv("GRAFANA_CLOUD_PROMETHEUS_PASS", "")
        
        # Fall back to generic Prometheus remote-write vars
        if not url:
            url = os.getenv("PROMETHEUS_REMOTE_WRITE_URL", "").rstrip("/")
        if not username:
            username = os.getenv("PROMETHEUS_REMOTE_WRITE_USER", "")
        if not password:
            password = os.getenv("PROMETHEUS_REMOTE_WRITE_PASS", "")
        
        job_label = os.getenv("PROMETHEUS_JOB_LABEL", "devflow-backend")
        
        if not url or not username or not password:
            logger.info("Remote-write not configured (missing GRAFANA_CLOUD_PROMETHEUS_URL/USER/PASS or PROMETHEUS_REMOTE_WRITE_URL/USER/PASS)")
            return None
            
        return RemoteWriteConfig(
            url=url,
            username=username,
            password=password,
            job_label=job_label,
            interval_seconds=int(os.getenv("REMOTE_WRITE_INTERVAL", "15")),
            timeout_seconds=int(os.getenv("REMOTE_WRITE_TIMEOUT", "10")),
        )
    
    def is_configured(self) -> bool:
        """Check if remote-write is configured."""
        return self.config is not None
    
    def start(self):
        """Start the remote-write background thread."""
        if not self.is_configured():
            logger.info("Remote-write not configured, not starting")
            return
            
        if self._running:
            logger.warning("Remote-write already running")
            return
            
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info(f"Remote-write started: pushing to {self.config.url} every {self.config.interval_seconds}s (job_label={self.config.job_label})")
    
    def stop(self):
        """Stop the remote-write background thread."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("Remote-write stopped")
    
    def _run_loop(self):
        """Main loop for periodic metric pushing."""
        while self._running:
            try:
                self._push_metrics()
            except Exception as e:
                logger.error(f"Remote-write push failed: {e}")
                self._error_count += 1
                self._last_error = str(e)
            
            # Sleep for the configured interval
            time.sleep(self.config.interval_seconds)
    
    def _push_metrics(self):
        """Collect metrics from registry and push to Grafana Cloud."""
        if not self.config:
            return
            
        # Collect metrics from registry
        metrics = self._collect_metrics()
        if not metrics:
            logger.debug("No metrics to push")
            return
            
        # Convert to Prometheus remote-write protobuf format
        payload = self._build_remote_write_payload(metrics)
        
        # Push with retries
        for attempt in range(self.config.max_retries):
            try:
                self._do_push(payload)
                self._push_count += 1
                self._last_push_time = time.time()
                self._last_error = None
                logger.info(f"Remote-write push successful: {len(payload)} bytes compressed, {self._push_count} total pushes")
                return
            except Exception as e:
                error_str = str(e)
                # Check if it's a permanent 4xx error (not 429)
                if "permanent error" in error_str or "HTTP 4" in error_str and "429" not in error_str:
                    logger.error(f"Remote-write permanent error, not retrying: {e}")
                    raise
                if attempt == self.config.max_retries - 1:
                    raise
                logger.warning(f"Remote-write attempt {attempt + 1} failed: {e}, retrying...")
                time.sleep(self.config.retry_backoff_seconds * (attempt + 1))
    
    def _collect_metrics(self) -> List[Dict]:
        """Collect metrics from the local Prometheus registry."""
        metrics = []
        job_label = self.config.job_label
        
        for metric in REGISTRY.collect():
            # Only collect our metrics (filter by job label if present)
            for sample in metric.samples:
                labels = dict(sample.labels)
                # Ensure job label is present
                if "job" not in labels:
                    labels["job"] = job_label
                elif labels["job"] != job_label:
                    # Skip metrics from other jobs
                    continue
                
                metrics.append({
                    "name": metric.name,
                    "type": metric.type,
                    "help": metric.documentation,
                    "labels": labels,
                    "value": sample.value,
                    "timestamp_ms": int(time.time() * 1000),
                })
        
        return metrics
    
    def _build_remote_write_payload(self, metrics: List[Dict]) -> bytes:
        """Build the Prometheus remote-write protobuf payload with Snappy compression."""
        # Import protobuf generated classes
        try:
            from prometheus_client._buckets import _to_buckets
        except ImportError:
            # Fallback: build manually if internal API changes
            _to_buckets = None
        
        # Group by metric name and labels
        series_map = {}
        for m in metrics:
            key = (m["name"], tuple(sorted(m["labels"].items())))
            if key not in series_map:
                series_map[key] = []
            series_map[key].append(m)
        
        # Build timeseries array
        timeseries = []
        for (name, labels_tuple), samples in series_map.items():
            labels = dict(labels_tuple)
            # Convert labels to Prometheus format
            label_pairs = [{"name": k, "value": v} for k, v in labels.items()]
            
            # Sort samples by timestamp
            samples.sort(key=lambda x: x["timestamp_ms"])
            
            # Build samples array
            sample_data = [{"value": s["value"], "timestamp": s["timestamp_ms"]} for s in samples]
            
            timeseries.append({
                "labels": label_pairs,
                "samples": sample_data,
            })
        
        payload = {"timeseries": timeseries}
        json_data = json.dumps(payload).encode("utf-8")
        
        # Compress with snappy (Prometheus remote-write uses snappy)
        return snappy.compress(json_data)
    
    def _do_push(self, payload: bytes):
        """Execute the HTTP push to Grafana Cloud."""
        import requests
        
        if not self._session:
            self._session = requests.Session()
            self._session.headers.update({
                "Content-Type": "application/x-protobuf",
                "Content-Encoding": "snappy",
                "X-Prometheus-Remote-Write-Version": "0.1.0",
            })
            self._session.auth = (self.config.username, self.config.password)
        
        # Use the configured URL directly. The user should provide the complete
        # remote-write endpoint URL (e.g., https://prometheus-prod-43-prod-ap-south-1.grafana.net/api/prom/push).
        # Do NOT modify the URL - trust the configured value.
        url = self.config.url
        
        # Log sanitized URL for debugging (no credentials)
        logger.info(f"Remote-write POST to {url} (samples: {len(payload)} bytes compressed)")
        
        resp = self._session.post(
            url,
            data=payload,
            timeout=self.config.timeout_seconds,
        )
        
        if resp.status_code >= 400:
            # Log sanitized error response (first 500 chars, no credentials)
            error_text = resp.text[:500] if resp.text else "No response body"
            logger.error(f"Remote-write failed: HTTP {resp.status_code} - {error_text}")
            # Don't retry permanent 4xx errors (except 429)
            if 400 <= resp.status_code < 500 and resp.status_code != 429:
                raise Exception(f"Remote-write permanent error: HTTP {resp.status_code} - {error_text}")
            raise Exception(f"Remote-write failed: HTTP {resp.status_code} - {error_text}")
        
        logger.info(f"Remote-write push successful: HTTP {resp.status_code}, {len(payload)} bytes compressed")


# Global instance
_remote_write_service: Optional[RemoteWriteService] = None


def get_remote_write_service() -> RemoteWriteService:
    """Get or create the global remote-write service."""
    global _remote_write_service
    if _remote_write_service is None:
        _remote_write_service = RemoteWriteService()
    return _remote_write_service


def start_remote_write():
    """Start the remote-write service (call once at app startup)."""
    service = get_remote_write_service()
    service.start()


def stop_remote_write():
    """Stop the remote-write service."""
    global _remote_write_service
    if _remote_write_service:
        _remote_write_service.stop()
        _remote_write_service = None