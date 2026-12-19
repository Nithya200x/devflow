import os
import time
import psutil
from collections import deque
from threading import Lock
from prometheus_client import REGISTRY


JOB_LABEL = os.getenv("PROMETHEUS_JOB_LABEL", "devflow-backend")


_request_ring = deque(maxlen=20)  # 5 minutes * 4 samples per minute (every 15s)
_ring_lock = Lock()
_start_time = time.monotonic()


def _sample_loop():
    """Background thread to sample request rate every 15 seconds."""
    while True:
        time.sleep(15)
        _sample_now()


def _sample_now():
    """Sample current total requests and timestamp."""
    total = 0
    for metric in REGISTRY.collect():
        if metric.name == "devflow_http_requests_total":
            for sample in metric.samples:
                if sample.labels.get("job") == JOB_LABEL:
                    total += sample.value
    with _ring_lock:
        _request_ring.append((time.monotonic(), total))


def start_metrics_sampler():
    """Start the background sampling thread (call once at app startup)."""
    import threading
    t = threading.Thread(target=_sample_loop, daemon=True)
    t.start()


def compute_requests_per_second():
    """Compute requests per second from the ring buffer (5-minute window)."""
    with _ring_lock:
        if len(_request_ring) < 2:
            return 0.0
        now = time.monotonic()
        cutoff = now - 300  # 5 minutes
        relevant = [(ts, val) for ts, val in _request_ring if ts >= cutoff]
        if len(relevant) < 2:
            return 0.0
        first_ts, first_val = relevant[0]
        last_ts, last_val = relevant[-1]
        dt = last_ts - first_ts
        if dt <= 0:
            return 0.0
        return (last_val - first_val) / dt


def compute_error_rate():
    """Compute error rate (5xx / total) from prometheus counters."""
    total_requests = 0
    total_errors = 0
    for metric in REGISTRY.collect():
        if metric.name == "devflow_http_requests_total":
            for sample in metric.samples:
                if sample.labels.get("job") == JOB_LABEL:
                    total_requests += sample.value
        elif metric.name == "devflow_http_errors_total":
            for sample in metric.samples:
                if sample.labels.get("job") == JOB_LABEL:
                    total_errors += sample.value
    if total_requests == 0:
        return 0.0
    return (total_errors / total_requests) * 100


def compute_p95_latency():
    """Compute p95 latency from histogram buckets."""
    bucket_sums = {}
    total_count = 0
    for metric in REGISTRY.collect():
        if metric.name == "devflow_http_request_duration_seconds_bucket":
            for sample in metric.samples:
                if sample.labels.get("job") == JOB_LABEL:
                    le = sample.labels.get("le", "+Inf")
                    try:
                        le_val = float(le) if le != "+Inf" else float("inf")
                    except ValueError:
                        continue
                    bucket_sums[le_val] = bucket_sums.get(le_val, 0) + sample.value
        elif metric.name == "devflow_http_request_duration_seconds_count":
            for sample in metric.samples:
                if sample.labels.get("job") == JOB_LABEL:
                    total_count += sample.value
    if total_count == 0 or not bucket_sums:
        return 0.0
    target = total_count * 0.95
    cumulative = 0.0
    for le in sorted(bucket_sums.keys()):
        cumulative += bucket_sums[le]
        if cumulative >= target:
            return le
    return max(bucket_sums.keys())


def get_memory_mb():
    """Get process resident memory in MB."""
    try:
        process = psutil.Process(os.getpid())
        return round(process.memory_info().rss / (1024 * 1024), 2)
    except Exception:
        return 0.0


def get_cpu_percent():
    """Get process CPU usage as percentage."""
    try:
        process = psutil.Process(os.getpid())
        return round(process.cpu_percent(interval=0.1), 2)
    except Exception:
        return 0.0


def get_uptime_seconds():
    """Get process uptime in seconds."""
    return round(time.monotonic() - _start_time, 2)


def get_active_requests():
    """Get current active requests from gauge."""
    try:
        for metric in REGISTRY.collect():
            if metric.name == "devflow_active_requests":
                for sample in metric.samples:
                    if sample.labels.get("job") == JOB_LABEL:
                        return int(sample.value)
    except Exception:
        pass
    return 0


def get_total_requests():
    """Get total requests from counter."""
    total = 0
    for metric in REGISTRY.collect():
        if metric.name == "devflow_http_requests_total":
            for sample in metric.samples:
                if sample.labels.get("job") == JOB_LABEL:
                    total += sample.value
    return int(total)


def get_total_errors():
    """Get total errors from counter."""
    total = 0
    for metric in REGISTRY.collect():
        if metric.name == "devflow_http_errors_total":
            for sample in metric.samples:
                if sample.labels.get("job") == JOB_LABEL:
                    total += sample.value
    return int(total)


def get_metrics_summary():
    """Get complete metrics summary for the Analytics page."""
    return {
        "status": "healthy",
        "totalRequests": get_total_requests(),
        "requestsPerSecond": round(compute_requests_per_second(), 2),
        "errorRate": round(compute_error_rate(), 2),
        "p95LatencyMs": round(compute_p95_latency() * 1000, 2),
        "activeRequests": get_active_requests(),
        "memoryMb": get_memory_mb(),
        "cpuPercent": get_cpu_percent(),
        "uptimeSeconds": get_uptime_seconds(),
    }
