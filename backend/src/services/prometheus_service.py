import logging
import os
import time
from typing import Any, Dict, List, Optional
import requests

logger = logging.getLogger(__name__)


class PrometheusServiceError(Exception):
    pass


class PrometheusService:
    def __init__(self):
        raw = os.getenv("PROMETHEUS_URL", "").rstrip("/")
        self._username = os.getenv("PROMETHEUS_USERNAME", "")
        self._password = os.getenv("PROMETHEUS_PASSWORD", "")
        self._token = os.getenv("PROMETHEUS_TOKEN", "")
        self._base_url = self._normalize_url(raw)
        self._connected = False
        self._version = ""
        self._session: Optional[requests.Session] = None
        self._connect_time = 0.0

    @staticmethod
    def _normalize_url(url: str) -> str:
        if not url:
            return url
        url = url.rstrip("/")
        if "grafana" in url and "/api/prom" not in url:
            url = url + "/api/prom"
        return url

    def _setup_session(self):
        if self._session is not None:
            return
        self._session = requests.Session()
        self._session.headers.update({"Accept": "application/json"})
        if self._token:
            self._session.headers.update({"Authorization": f"Bearer {self._token}"})
        elif self._username and self._password:
            self._session.auth = (self._username, self._password)
        elif "grafana" in self._base_url:
            logger.warning(
                "Grafana Cloud Prometheus URL configured but PROMETHEUS_USERNAME and "
                "PROMETHEUS_PASSWORD are not set — queries will be rejected"
            )

    def connect(self) -> bool:
        if not self._base_url:
            self._connected = False
            self.connected = False
            return False
        self._setup_session()
        try:
            # Try buildinfo first for version
            build_resp = self._session.get(
                f"{self._base_url}/api/v1/buildinfo",
                timeout=5,
            )
            if build_resp.status_code == 200:
                build_data = build_resp.json()
                if build_data.get("status") == "success" and "version" in build_data.get("data", {}):
                    self._version = build_data["data"]["version"]
                    logger.info(f"Prometheus version from buildinfo: {self._version}")
            
            # Then check connectivity with 'up' query
            resp = self._session.get(
                f"{self._base_url}/api/v1/query",
                params={"query": "up"},
                timeout=5,
            )
            if resp.status_code == 200:
                self._connected = True
                self.connected = True
                # Try to get version from 'up' query result if not already set
                if not self._version:
                    data = resp.json()
                    result = data.get("data", {}).get("result", [])
                    if result:
                        for item in result:
                            metric = item.get("metric", {})
                            if "version" in metric:
                                self._version = metric["version"]
                                break
                self._connect_time = time.time()
                logger.info(f"Connected to Prometheus at {self._base_url} (version: {self._version})")
                return True
        except requests.RequestException as e:
            logger.warning(f"Prometheus connection failed: {e}")
        self._connected = False
        self.connected = False
        return False

    @property
    def version(self):
        return self._version

    def instant_query(self, query: str) -> Dict[str, Any]:
        """Alias for query method for backward compatibility."""
        return self.query(query)

    def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        if not self._session:
            self._setup_session()
        if not self._connected:
            self.connect()
        url = f"{self._base_url}{endpoint}"
        try:
            resp = self._session.request(method, url, timeout=kwargs.pop("timeout", 10), **kwargs)
            if resp.status_code == 200:
                return resp.json()
            logger.warning(f"Prometheus {method} {endpoint} failed: HTTP {resp.status_code}")
            return {"status": "error", "error": f"HTTP {resp.status_code}"}
        except requests.RequestException as e:
            logger.error(f"Prometheus request failed: {e}")
            return {"status": "error", "error": str(e)}

    def query(self, query: str, time: str = None) -> Dict[str, Any]:
        params = {"query": query}
        if time:
            params["time"] = time
        if not self._session:
            self._setup_session()
        if not self._connected:
            self.connect()
        try:
            resp = self._session.get(
                f"{self._base_url}/api/v1/query",
                params=params,
                timeout=10,
            )
            if resp.status_code == 200:
                return resp.json()
            logger.warning(f"Prometheus GET /api/v1/query failed: HTTP {resp.status_code}")
            return {"status": "error", "error": f"HTTP {resp.status_code}"}
        except requests.RequestException as e:
            logger.error(f"Prometheus request failed: {e}")
            return {"status": "error", "error": str(e)}

    def range_query(self, query: str, start: str, end: str, step: str = "15s") -> Dict[str, Any]:
        params = {"query": query, "start": start, "end": end, "step": step}
        if not self._session:
            self._setup_session()
        if not self._connected:
            self.connect()
        try:
            resp = self._session.get(
                f"{self._base_url}/api/v1/query_range",
                params=params,
                timeout=10,
            )
            if resp.status_code == 200:
                return resp.json()
            logger.warning(f"Prometheus GET /api/v1/query_range failed: HTTP {resp.status_code}")
            return {"status": "error", "error": f"HTTP {resp.status_code}"}
        except requests.RequestException as e:
            logger.error(f"Prometheus request failed: {e}")
            return {"status": "error", "error": str(e)}

    def label_values(self, label: str) -> Dict[str, Any]:
        """Get all values for a label (e.g., __name__ for metric names)."""
        if not self._base_url:
            return {"status": "error", "error": "PROMETHEUS_URL not configured", "data": {"result": []}}
        
        if not self._connected:
            self.connect()
        
        if not self._session:
            self._setup_session()
        
        try:
            resp = self._session.get(
                f"{self._base_url}/api/v1/label/{label}/values",
                timeout=10,
            )
            if resp.status_code == 200:
                return resp.json()
            logger.warning(f"label_values failed: HTTP {resp.status_code}")
            return {"status": "error", "error": f"HTTP {resp.status_code}", "data": {"result": []}}
        except requests.RequestException as e:
            logger.error(f"label_values request failed: {e}")
            return {"status": "error", "error": str(e), "data": {"result": []}}

    def get_cpu_metrics(self, namespace: str = "", pod: str = "") -> Dict[str, Any]:
        queries = {}
        if pod and namespace:
            queries["cpu_usage"] = f'sum(rate(container_cpu_usage_seconds_total{{namespace="{namespace}",pod="{pod}"}}[5m])) by (container) * 100'
            queries["cpu_limit"] = f'sum(kube_pod_container_resource_limits{{namespace="{namespace}",pod="{pod}",resource="cpu"}})/1000'
        return self._batch_query(queries)

    def get_memory_metrics(self, namespace: str = "", pod: str = "") -> Dict[str, Any]:
        queries = {}
        if pod and namespace:
            queries["memory_usage"] = f'sum(container_memory_working_set_bytes{{namespace="{namespace}",pod="{pod}"}})'
            queries["memory_limit"] = f'sum(kube_pod_container_resource_limits{{namespace="{namespace}",pod="{pod}",resource="memory"}})'
        return self._batch_query(queries)

    def get_disk_metrics(self, namespace: str = "", pod: str = "") -> Dict[str, Any]:
        queries = {}
        if pod and namespace:
            queries["disk_reads"] = f'rate(container_fs_reads_bytes_total{{namespace="{namespace}",pod="{pod}"}}[5m])'
            queries["disk_writes"] = f'rate(container_fs_writes_bytes_total{{namespace="{namespace}",pod="{pod}"}}[5m])'
        return self._batch_query(queries)

    def get_network_metrics(self, namespace: str = "", pod: str = "") -> Dict[str, Any]:
        queries = {}
        if pod and namespace:
            queries["network_rx"] = f'rate(container_network_receive_bytes_total{{namespace="{namespace}",pod="{pod}"}}[5m])'
            queries["network_tx"] = f'rate(container_network_transmit_bytes_total{{namespace="{namespace}",pod="{pod}"}}[5m])'
        return self._batch_query(queries)

    def get_deployment_metrics(self, namespace: str = "", deployment: str = "") -> Dict[str, Any]:
        queries = {}
        if deployment and namespace:
            queries["replicas_available"] = f'kube_deployment_status_replicas_available{{namespace="{namespace}",deployment="{deployment}"}}'
            queries["replicas_desired"] = f'kube_deployment_status_replicas{{namespace="{namespace}",deployment="{deployment}"}}'
        return self._batch_query(queries)

    def get_node_metrics(self, node: str = "") -> Dict[str, Any]:
        queries = {}
        if node:
            queries["node_cpu"] = f'rate(node_cpu_seconds_total{{node="{node}",mode="system"}}[5m])'
            queries["node_memory"] = f'node_memory_MemAvailable_bytes{{node="{node}"}}'
        return self._batch_query(queries)

    def get_service_metrics(self, namespace: str = "", service: str = "") -> Dict[str, Any]:
        queries = {}
        if service and namespace:
            queries["service_up"] = f'up{{namespace="{namespace}",service="{service}"}}'
        if namespace:
            queries["namespace_services"] = f'count(up{{namespace="{namespace}"}})'
        return self._batch_query(queries)

    def get_error_rate(self, namespace: str = "", pod: str = "") -> Dict[str, Any]:
        queries = {}
        if pod and namespace:
            queries["error_rate"] = f'sum(rate(http_requests_total{{namespace="{namespace}",pod="{pod}",status=~"5.."}}[5m])) / sum(rate(http_requests_total{{namespace="{namespace}",pod="{pod}"}}[5m])) * 100'
        return self._batch_query(queries)

    def get_request_rate(self, namespace: str = "", pod: str = "") -> Dict[str, Any]:
        queries = {}
        if pod and namespace:
            queries["request_rate"] = f'sum(rate(http_requests_total{{namespace="{namespace}",pod="{pod}"}}[5m]))'
        return self._batch_query(queries)

    def get_latency(self, namespace: str = "", pod: str = "") -> Dict[str, Any]:
        queries = {}
        if pod and namespace:
            queries["latency_p99"] = f'histogram_quantile(0.99, sum(rate(http_request_duration_seconds_bucket{{namespace="{namespace}",pod="{pod}"}}[5m])) by (le))'
        return self._batch_query(queries)

    def get_pod_metrics(self, namespace: str = "", pod: str = "") -> Dict[str, Any]:
        return {
            "cpu": self.get_cpu_metrics(namespace, pod),
            "memory": self.get_memory_metrics(namespace, pod),
            "disk": self.get_disk_metrics(namespace, pod),
            "network": self.get_network_metrics(namespace, pod),
        }

    def get_container_metrics(self, container_id: str = "") -> Dict[str, Any]:
        queries = {}
        if container_id:
            queries["container_cpu"] = f'rate(container_cpu_usage_seconds_total{{id="/docker/{container_id}"}}[5m])'
            queries["container_memory"] = f'container_memory_working_set_bytes{{id="/docker/{container_id}"}}'
        return self._batch_query(queries)

    def _batch_query(self, queries: Dict[str, str]) -> Dict[str, Any]:
        results = {}
        for name, q in queries.items():
            results[name] = self.query(q)
        return results

    def health_check(self) -> Dict[str, Any]:
        if not self._base_url:
            return {
                "status": "not_configured",
                "connected": False,
                "error": "PROMETHEUS_URL not configured",
                "version": "",
                "latency_ms": 0,
            }

        if not self._connected:
            self.connect()

        if not self._session:
            self._setup_session()

        try:
            start = time.time()
            resp = self._session.get(
                f"{self._base_url}/api/v1/query",
                params={"query": "up"},
                timeout=5,
            )
            elapsed = (time.time() - start) * 1000
            if resp.status_code == 200:
                data = resp.json()
                result_count = len(data.get("data", {}).get("result", []))
                return {
                    "status": "healthy",
                    "connected": True,
                    "has_metrics": result_count > 0,
                    "version": self._version or "unknown",
                    "latency_ms": round(elapsed, 2),
                    "error": None,
                }
            self._connected = False
            return {
                "status": "connection_failed",
                "connected": False,
                "version": "",
                "latency_ms": round(elapsed, 2),
                "error": f"HTTP {resp.status_code}",
            }
        except requests.RequestException as e:
            self._connected = False
            return {
                "status": "connection_failed",
                "connected": False,
                "version": "",
                "latency_ms": 0,
                "error": str(e),
            }

    def list_active_alerts(self) -> List[Dict[str, Any]]:
        result = self.query("ALERTS{alertstate='firing'}")
        alerts = []
        try:
            for series in (result.get("data", {}).get("result", [])):
                metric = series.get("metric", {})
                alerts.append({
                    "alertname": metric.get("alertname", ""),
                    "severity": metric.get("severity", ""),
                    "alertstate": metric.get("alertstate", ""),
                    "instance": metric.get("instance", ""),
                    "job": metric.get("job", ""),
                    "namespace": metric.get("namespace", ""),
                    "pod": metric.get("pod", ""),
                    "value": series.get("value", [None, None])[1],
                })
        except Exception as e:
            logger.debug(f"Failed to parse alerts: {e}")
        return alerts


prometheus_service = PrometheusService()