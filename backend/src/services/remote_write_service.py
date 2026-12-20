import os
import random
import time
import logging
import threading
from datetime import datetime, timezone
import snappy
from typing import Dict, List, Optional
from dataclasses import dataclass
from prometheus_client import REGISTRY

from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from google.protobuf import reflection as _reflection
from google.protobuf import symbol_database as _symbol_database
from google.protobuf import descriptor_pb2

# Build descriptors programmatically
_sym_db = _symbol_database.Default()

# File descriptor
file_desc = descriptor_pb2.FileDescriptorProto()
file_desc.name = "prometheus_remote_write.proto"
file_desc.package = "prometheus"
file_desc.syntax = "proto3"

# WriteRequest
write_request_desc = file_desc.message_type.add()
write_request_desc.name = "WriteRequest"
ts_field = write_request_desc.field.add()
ts_field.name = "timeseries"
ts_field.number = 1
ts_field.label = descriptor_pb2.FieldDescriptorProto.LABEL_REPEATED
ts_field.type = descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE
ts_field.type_name = ".prometheus.TimeSeries"

# TimeSeries
time_series_desc = file_desc.message_type.add()
time_series_desc.name = "TimeSeries"
labels_field = time_series_desc.field.add()
labels_field.name = "labels"
labels_field.number = 1
labels_field.label = descriptor_pb2.FieldDescriptorProto.LABEL_REPEATED
labels_field.type = descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE
labels_field.type_name = ".prometheus.Label"

samples_field = time_series_desc.field.add()
samples_field.name = "samples"
samples_field.number = 2
samples_field.label = descriptor_pb2.FieldDescriptorProto.LABEL_REPEATED
samples_field.type = descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE
samples_field.type_name = ".prometheus.Sample"

# Label
label_desc = file_desc.message_type.add()
label_desc.name = "Label"
name_field = label_desc.field.add()
name_field.name = "name"
name_field.number = 1
name_field.label = descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL
name_field.type = descriptor_pb2.FieldDescriptorProto.TYPE_STRING

value_field = label_desc.field.add()
value_field.name = "value"
value_field.number = 2
value_field.label = descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL
value_field.type = descriptor_pb2.FieldDescriptorProto.TYPE_STRING

# Sample
sample_desc = file_desc.message_type.add()
sample_desc.name = "Sample"
sample_value_field = sample_desc.field.add()
sample_value_field.name = "value"
sample_value_field.number = 1
sample_value_field.label = descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL
sample_value_field.type = descriptor_pb2.FieldDescriptorProto.TYPE_DOUBLE

sample_timestamp_field = sample_desc.field.add()
sample_timestamp_field.name = "timestamp"
sample_timestamp_field.number = 2
sample_timestamp_field.label = descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL
sample_timestamp_field.type = descriptor_pb2.FieldDescriptorProto.TYPE_INT64

# Create message classes using reflection
file_desc_obj = _descriptor.FileDescriptor(
    name="prometheus_remote_write.proto",
    package="prometheus",
    syntax="proto3",
    serialized_pb=file_desc.SerializeToString(),
)

WriteRequest = _reflection.GeneratedProtocolMessageType(
    'WriteRequest',
    (_message.Message,),
    {
        'DESCRIPTOR': file_desc_obj.message_types_by_name['WriteRequest'],
        '__module__': 'prometheus_remote_write_pb2',
    }
)

TimeSeries = _reflection.GeneratedProtocolMessageType(
    'TimeSeries',
    (_message.Message,),
    {
        'DESCRIPTOR': file_desc_obj.message_types_by_name['TimeSeries'],
        '__module__': 'prometheus_remote_write_pb2',
    }
)

Label = _reflection.GeneratedProtocolMessageType(
    'Label',
    (_message.Message,),
    {
        'DESCRIPTOR': file_desc_obj.message_types_by_name['Label'],
        '__module__': 'prometheus_remote_write_pb2',
    }
)

Sample = _reflection.GeneratedProtocolMessageType(
    'Sample',
    (_message.Message,),
    {
        'DESCRIPTOR': file_desc_obj.message_types_by_name['Sample'],
        '__module__': 'prometheus_remote_write_pb2',
    }
)

logger = logging.getLogger(__name__)


class RemoteWriteError(Exception):
    """Base error for remote-write failures."""


class RemoteWritePermanentError(RemoteWriteError):
    """Permanent 4xx error (not 429); do not retry."""


class RemoteWriteRetryableError(RemoteWriteError):
    """Retryable error (429 or 5xx) with an optional Retry-After delay (seconds)."""

    def __init__(self, message: str, retry_after: Optional[float] = None):
        super().__init__(message)
        self.retry_after = retry_after


def _backoff_with_jitter(attempt: int, base_seconds: float,
                         max_seconds: float) -> float:
    """Bounded exponential backoff with jitter.

    delay = min(base * 2^attempt + uniform(0, base), max_seconds)
    """
    delay = base_seconds * (2 ** attempt)
    delay += random.uniform(0, base_seconds)
    return min(delay, max_seconds)
@dataclass
class RemoteWriteConfig:
    """Configuration for Grafana Cloud remote-write."""

    url: str
    username: str
    password: str
    job_label: str = "devflow-backend"
    interval_seconds: int = 30
    timeout_seconds: int = 10
    max_retries: int = 3
    retry_backoff_seconds: int = 5
    max_backoff_seconds: int = 120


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
        self._last_push_timestamp: Optional[str] = None
        self._push_count = 0
        self._error_count = 0
        self._last_error: Optional[str] = None
        # Guard against overlapping push cycles; only one push in flight at a time.
        self._push_lock = threading.Lock()
        self._next_push_time = 0
        # Track last collected sample names for production diagnostics
        self._last_collected_sample_names: list = []

    def _load_from_env(self) -> Optional[RemoteWriteConfig]:
        """Load configuration from environment variables.
        
        Supports both naming conventions:
        - GRAFANA_CLOUD_PROMETHEUS_URL/USER/PASS (Grafana Cloud specific)
        - PROMETHEUS_REMOTE_WRITE_URL/USER/PASS (generic Prometheus remote-write)
        """
        # Explicit remote-write configuration takes precedence. PROMETHEUS_URL
        # (and PROMETHEUS_USERNAME/PASSWORD) are read/query endpoint credentials
        # used by prometheus_service.py -- they must NOT be used as the
        # remote-write POST endpoint (read endpoint is /api/prom, write is
        # /api/prom/push). Never append anything to a valid /api/prom/push URL.
        url = (
            os.getenv("PROMETHEUS_REMOTE_WRITE_URL", "")
            or os.getenv("GRAFANA_CLOUD_PROMETHEUS_URL", "")
        ).rstrip("/")
        username = (
            os.getenv("PROMETHEUS_REMOTE_WRITE_USERNAME", "")
            or os.getenv("PROMETHEUS_REMOTE_WRITE_USER", "")
            or os.getenv("GRAFANA_CLOUD_PROMETHEUS_USER", "")
            or os.getenv("GRAFANA_CLOUD_PROMETHEUS_USERNAME", "")
        )
        password = (
            os.getenv("PROMETHEUS_REMOTE_WRITE_PASSWORD", "")
            or os.getenv("PROMETHEUS_REMOTE_WRITE_PASS", "")
            or os.getenv("GRAFANA_CLOUD_PROMETHEUS_PASS", "")
            or os.getenv("GRAFANA_CLOUD_PROMETHEUS_PASSWORD", "")
        )

        job_label = os.getenv("PROMETHEUS_JOB_LABEL", "devflow-backend")

        if not url or not username or not password:
            logger.info(
                "Remote-write not configured (missing "
                "PROMETHEUS_REMOTE_WRITE_URL/USER/PASS or "
                "GRAFANA_CLOUD_PROMETHEUS_URL/USER/PASS)")
            return None
            
        return RemoteWriteConfig(
            url=url,
            username=username,
            password=password,
            job_label=job_label,
            interval_seconds=int(os.getenv("REMOTE_WRITE_INTERVAL", "30")),
            timeout_seconds=int(os.getenv("REMOTE_WRITE_TIMEOUT", "10")),
            max_backoff_seconds=int(os.getenv("REMOTE_WRITE_MAX_BACKOFF", "120")),
        )
    
    def is_configured(self) -> bool:
        """Check if remote-write is configured."""
        return self.config is not None

    def get_status(self) -> Dict:
        """Return a sanitized diagnostics summary (no credentials)."""
        return {
            "configured": self.is_configured(),
            "running": self._running,
            "job_label": self.config.job_label if self.config else None,
            "push_count": self._push_count,
            "error_count": self._error_count,
            "last_error": self._last_error,
            "last_push_time": self._last_push_time,
            "last_push_timestamp": self._last_push_timestamp,
            "interval_seconds": self.config.interval_seconds if self.config else None,
            "max_backoff_seconds": self.config.max_backoff_seconds if self.config else None,
            "pid": os.getpid(),
            "registry": id(REGISTRY),
            "last_collected_sample_names": sorted(self._last_collected_sample_names),
        }
    
    def start(self):
        """Start the remote-write background thread."""
        if not self.is_configured():
            logger.info("Remote-write not configured, not starting")
            return
            
        if self._running:
            logger.warning("Remote-write already running")
            return
            
        self._running = True
        self._next_push_time = time.monotonic()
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
        """Main loop for periodic metric pushing.

        Pushes at most once per interval and never overlaps push cycles. If a
        push takes longer than the interval, the next push is scheduled
        interval seconds after the previous push *started* (not after it
        finished), keeping the long-term rate at ~1 push per interval.
        """
        while self._running:
            now = time.monotonic()
            if now < self._next_push_time:
                # Sleep until the next scheduled push (bounded so stop is responsive).
                sleep_for = min(self._next_push_time - now, 1.0)
                time.sleep(sleep_for)
                continue

            self._next_push_time = now + self.config.interval_seconds

            # Only one push in flight at a time; skip this cycle if a push is
            # already running (should not happen with the scheduler above, but
            # guards against re-entrancy).
            if not self._push_lock.acquire(blocking=False):
                logger.debug("Remote-write push already in flight; skipping cycle")
                continue

            try:
                self._push_metrics()
            except RemoteWritePermanentError as e:
                self._error_count += 1
                self._last_error = str(e)
                logger.error("Remote-write permanent error: %s", e)
            except RemoteWriteRetryableError as e:
                self._error_count += 1
                self._last_error = str(e)
                # Honor Retry-After when the server tells us to slow down.
                retry_after = e.retry_after if e.retry_after is not None else \
                    self.config.retry_backoff_seconds
                # Push back the next push time so we don't hammer the tenant.
                self._next_push_time = time.monotonic() + min(retry_after,
                                                              self.config.max_backoff_seconds)
                logger.warning(
                    "Remote-write retryable error; backing off %ss: %s",
                    min(retry_after, self.config.max_backoff_seconds), e,
                )
            except Exception as e:
                self._error_count += 1
                self._last_error = str(e)
                logger.error("Remote-write push failed: %s", e)
            finally:
                self._push_lock.release()

    
    def _push_metrics(self):
        """Collect metrics from registry and push to Grafana Cloud."""
        if not self.config:
            return

        # Collect metrics from registry
        metrics = self._collect_metrics()
        if not metrics:
            logger.debug("No metrics to push")
            return

        # Diagnostics: log what is about to be pushed (no credentials)
        family_names = sorted({m["name"] for m in metrics})
        sample_names = sorted({m["name"] for m in metrics})
        self._last_collected_sample_names = sample_names
        logger.info(
            "Remote-write diagnostics pid=%s registry=%s families=%d samples=%d "
            "families=%s sample_names=%s",
            os.getpid(),
            id(REGISTRY),
            len(family_names),
            len(metrics),
            family_names,
            sample_names,
        )

        # Convert to Prometheus remote-write protobuf format
        payload = self._build_remote_write_payload(metrics)

        # Push with bounded exponential backoff + jitter
        last_error = None
        for attempt in range(self.config.max_retries):
            try:
                self._do_push(payload)
                self._push_count += 1
                self._last_push_time = time.time()
                self._last_push_timestamp = datetime.now(timezone.utc).isoformat()
                self._last_error = None
                logger.info(
                    "Remote-write push successful pid=%s registry=%s samples=%d "
                    "bytes_compressed=%d total_pushes=%d last_push=%s",
                    os.getpid(),
                    id(REGISTRY),
                    len(metrics),
                    len(payload),
                    self._push_count,
                    self._last_push_timestamp,
                )
                return
            except RemoteWritePermanentError as e:
                last_error = e
                logger.error("Remote-write permanent error pid=%s registry=%s: %s",
                             os.getpid(), id(REGISTRY), e)
                raise
            except RemoteWriteRetryableError as e:
                last_error = e
                self._error_count += 1
                self._last_error = str(e)
                if attempt == self.config.max_retries - 1:
                    logger.error(
                        "Remote-write push failed pid=%s registry=%s after %d attempts: %s",
                        os.getpid(), id(REGISTRY), self.config.max_retries, e,
                    )
                    raise
                # Bounded exponential backoff with jitter before retrying.
                sleep_for = _backoff_with_jitter(
                    attempt, self.config.retry_backoff_seconds,
                    self.config.max_backoff_seconds)
                logger.warning(
                    "Remote-write attempt %d failed; retrying in %.1fs: %s",
                    attempt + 1, sleep_for, e,
                )
                time.sleep(sleep_for)

        if last_error is not None:
            raise last_error


    
    def _collect_metrics(self) -> List[Dict]:
        """Collect metrics from the local Prometheus registry.

        Every sample's actual name, labels, value and timestamp are preserved.
        Counter suffixes (_total), histogram buckets (_bucket/_sum/_count/_created)
        and gauge names are kept intact by using sample.name (never metric.name).
        """
        metrics = []
        job_label = self.config.job_label
        family_names = []
        sample_names = []

        for metric in REGISTRY.collect():
            family_names.append(metric.name)
            for sample in metric.samples:
                labels = dict(sample.labels)
                # Ensure job label is present
                if "job" not in labels:
                    labels["job"] = job_label
                elif labels["job"] != job_label:
                    # Skip metrics from other jobs
                    continue

                # Preserve the sample's actual name (e.g. ..._total, ..._bucket,
                # ..._sum, ..._count) rather than the metric family base name.
                sample_names.append(sample.name)
                ts_ms = int(sample.timestamp * 1000) if sample.timestamp is not None else int(time.time() * 1000)

                metrics.append({
                    "name": sample.name,
                    "type": metric.type,
                    "help": metric.documentation,
                    "labels": labels,
                    "value": sample.value,
                    "timestamp_ms": ts_ms,
                })

        logger.debug(
            "Collected %d metric families, %d samples from registry %s (pid=%s)",
            len(family_names),
            len(metrics),
            id(REGISTRY),
            os.getpid(),
        )
        return metrics
    
    def _build_remote_write_payload(self, metrics: List[Dict]) -> bytes:
        """Build the Prometheus remote-write protobuf payload with Snappy compression."""
        # Group by metric name and labels
        series_map = {}
        for m in metrics:
            key = (m["name"], tuple(sorted(m["labels"].items())))
            if key not in series_map:
                series_map[key] = []
            series_map[key].append(m)

        # Build protobuf WriteRequest
        write_request = WriteRequest()

        for (name, labels_tuple), samples in series_map.items():
            labels = dict(labels_tuple)
            
            # Ensure __name__ label is present
            if "__name__" not in labels:
                labels["__name__"] = name

            # Sort samples by timestamp
            samples.sort(key=lambda x: x["timestamp_ms"])

            ts = TimeSeries()
            for label_name, label_value in sorted(labels.items()):
                label = Label(name=label_name, value=str(label_value))
                ts.labels.append(label)

            for sample in samples:
                s = Sample(value=float(sample["value"]), timestamp=int(sample["timestamp_ms"]))
                ts.samples.append(s)

            write_request.timeseries.append(ts)

        # Serialize to protobuf binary
        protobuf_data = write_request.SerializeToString()
        
        # Compress with raw snappy (Prometheus remote-write uses raw snappy, not framed)
        return snappy.compress(protobuf_data)
    
    def _do_push(self, payload: bytes):
        """Execute the HTTP push to Grafana Cloud.

        Raises RemoteWritePermanentError for permanent 4xx (not 429) and
        RemoteWriteRetryableError for 429/5xx, parsing Retry-After when present.
        """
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
        logger.info("Remote-write POST to %s (payload %d bytes compressed)", url, len(payload))

        resp = self._session.post(
            url,
            data=payload,
            timeout=self.config.timeout_seconds,
        )

        if resp.status_code >= 400:
            # Log sanitized error response (first 500 chars, no credentials)
            error_text = resp.text[:500] if resp.text else "No response body"
            logger.error("Remote-write failed: HTTP %d - %s", resp.status_code, error_text)

            # Parse Retry-After header for 429 (and any retryable response)
            retry_after = None
            retry_after_raw = resp.headers.get("Retry-After")
            if retry_after_raw is not None:
                try:
                    retry_after = float(retry_after_raw)
                except ValueError:
                    # Retry-After may be an HTTP-date; fall back to default backoff
                    retry_after = None

            if 400 <= resp.status_code < 500 and resp.status_code != 429:
                raise RemoteWritePermanentError(
                    f"Remote-write permanent error: HTTP {resp.status_code} - {error_text}")
            raise RemoteWriteRetryableError(
                f"Remote-write failed: HTTP {resp.status_code} - {error_text}",
                retry_after=retry_after,
            )

        logger.info("Remote-write push successful: HTTP %d, %d bytes compressed",
                    resp.status_code, len(payload))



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