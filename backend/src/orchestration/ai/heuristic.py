"""Deterministic, rule-based root cause analysis.

Used as a built-in fallback so the AI analysis flow always produces structured,
actionable results (including what to do to fix the error) even when:

* no LLM provider is configured (AI_PROVIDER is empty), or
* the configured provider fails, times out, or is rate-limited.

The output schema matches the JSON schema used by the LLM providers so the
rest of the pipeline (storage, API, UI) treats both engines identically.
"""

import json
import logging
import re
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

ENGINE_NAME = "heuristic"
ENGINE_MODEL = "local-rules-v1"

_RESOLUTION_BY_SEVERITY = {
    "critical": "4-8 hours",
    "high": "2-4 hours",
    "medium": "1-2 hours",
    "low": "30-60 minutes",
}

_SEVERITY_LABEL = {
    "critical": "Critical",
    "high": "High",
    "medium": "Medium",
    "low": "Low",
}

_RISK_BY_SEVERITY = {
    "critical": "Service is likely down or severely degraded; business impact is immediate and may include data loss or revenue impact.",
    "high": "Service degradation is active and affects a meaningful subset of users or a shared resource; needs prompt attention.",
    "medium": "Limited impact detected; may grow if left unresolved, so it should be triaged within the current shift.",
    "low": "Minor or transient impact; can be handled during normal working hours.",
}


class _Mode:
    def __init__(self, spec: Dict[str, Any]):
        self.id = spec["id"]
        self.name = spec["name"]
        self.keywords = spec.get("keywords", [])
        self.regexes = [re.compile(r, re.IGNORECASE) for r in spec.get("regexes", [])]
        self.root_cause = spec["root_cause"]
        self.confidence = float(spec.get("confidence", 0.7))
        self.severity = spec.get("severity", "medium")
        self.affected_components = spec.get("affected_components", [])
        self.possible_causes = spec.get("possible_causes", [])
        self.suggested_fixes = spec.get("suggested_fixes", [])
        self.preventive_actions = spec.get("preventive_actions", [])
        self.similar_patterns = spec.get("similar_patterns", [])
        self.requires_human = bool(spec.get("requires_human", False))

    def match_count(self, text: str) -> int:
        count = 0
        for kw in self.keywords:
            if kw in text:
                count += 1
        for pattern in self.regexes:
            if pattern.search(text):
                count += 1
        return count


MODES: List[Dict[str, Any]] = [
    {
        "id": "oom_killed",
        "name": "Out-of-Memory Kill",
        "keywords": [
            "oom",
            "out of memory",
            "oomkilled",
            "oom_killed",
            "memory limit exceeded",
            "memorylimit",
            "exited: 137",
            "exit_code: 137",
            "exitcode: 137",
            "exit code 137",
            "cannot allocate memory",
        ],
        "regexes": [r"exit[_ ]code[_: ]*137\b", r"exit\s*code\s*137"],
        "root_cause": "Container exceeded its memory limit and was killed by the OOM killer",
        "confidence": 0.88,
        "severity": "critical",
        "affected_components": ["container", "pod", "memory"],
        "possible_causes": [
            "Memory limit configured lower than application steady-state usage",
            "Memory leak in the application over time",
            "Insufficient heap/queue configuration for current load",
            "Node-level memory pressure triggering container evictions",
        ],
        "suggested_fixes": [
            "Increase the container memory limit (or request) and redeploy",
            "Restart or scale the pod to recover immediately while you investigate",
            "Inspect application logs for the allocation that pushed usage over the limit",
            "Check the node for memory pressure or other co-located memory-heavy pods",
            "If a memory leak is suspected, capture a heap dump before restarting",
        ],
        "preventive_actions": [
            "Add a memory usage dashboard and alert at 80% of the configured limit",
            "Review and tune JVM/heap or runtime memory settings to match the limit",
            "Add CPU/memory autoscaling (HPA/VPA) for the workload",
        ],
        "similar_patterns": ["memory leak over time", "heap exhaustion", "evicted pods"],
        "requires_human": False,
    },
    {
        "id": "crash_loop_backoff",
        "name": "CrashLoopBackOff",
        "keywords": [
            "crashloopbackoff",
            "crash loop",
            "back-off restarting failed container",
            "restart_count",
            "exited with error",
            "error (0)",
        ],
        "regexes": [r"crash\s*loop", r"restart\s*count\s*[:=]\s*[1-9]"],
        "root_cause": "Container keeps crashing and restarting (CrashLoopBackOff)",
        "confidence": 0.82,
        "severity": "high",
        "affected_components": ["container", "pod", "application"],
        "possible_causes": [
            "Startup command fails (missing env var, wrong working directory, bad entrypoint)",
            "Application crashes on boot due to config, migration, or dependency issue",
            "Probes are failing so the container is being restarted by kubelet",
            "Missing secrets/configmaps mounted by the container",
        ],
        "suggested_fixes": [
            "Fetch the last container logs with `kubectl logs <pod> --previous` to see the crash reason",
            "Validate environment variables, secrets, and configmaps are present and correct",
            "Run the container locally with the same image to reproduce the startup failure",
            "Temporarily disable failing liveness probe while debugging the boot crash",
            "Check resource limits; a too-strict CPU/memory limit can crash a container at startup",
        ],
        "preventive_actions": [
            "Add startup probes to avoid restart loops being treated as healthy",
            "Make the entrypoint fail fast with clear error messages in logs",
            "Smoke-test new images in a staging namespace before rollout",
        ],
        "similar_patterns": ["repeated container restarts", "failed startup"],
        "requires_human": False,
    },
    {
        "id": "image_pull_failure",
        "name": "Image Pull Failure",
        "keywords": [
            "imagepullbackoff",
            "errimagepull",
            "image pull",
            "pull access denied",
            "manifest unknown",
            "unauthorized",
            "registry",
            "tag not found",
            "repository does not exist",
        ],
        "regexes": [r"err\s*image\s*pull", r"pull\s*access\s*denied"],
        "root_cause": "The container image could not be pulled from the registry",
        "confidence": 0.85,
        "severity": "high",
        "affected_components": ["container", "image", "registry"],
        "possible_causes": [
            "Image tag does not exist or was overwritten",
            "Registry credentials are missing or wrong (image pull secret)",
            "Registry is private and no imagePullSecret is configured on the pod",
            "Network policy or firewall blocks access to the registry",
        ],
        "suggested_fixes": [
            "Verify the image tag exists: `docker manifest inspect <image>:<tag>`",
            "Create or update the imagePullSecret and reference it in the pod spec",
            "Check the node can reach the registry (DNS, egress rules, proxy) and retry",
            "If the tag was overwritten, rebuild/push the correct image",
            "Describe the pod to confirm the exact pull error: `kubectl describe pod <pod>`",
        ],
        "preventive_actions": [
            "Use immutable/digest-pinned image tags in production",
            "Mirror images to an internal registry to avoid upstream outages",
            "Configure registry webhooks or CI checks to fail on missing tags",
        ],
        "similar_patterns": ["ErrImagePull", "missing registry credentials"],
        "requires_human": False,
    },
    {
        "id": "failed_scheduling",
        "name": "Pod Scheduling Failure",
        "keywords": [
            "failedscheduling",
            "no nodes available",
            "insufficient cpu",
            "insufficient memory",
            "node affinity",
            "please check node selector",
            "didn't match node",
            "unschedulable",
        ],
        "regexes": [r"0/\d+\s+nodes\s+are\s+available"],
        "root_cause": "Pod could not be scheduled onto any node",
        "confidence": 0.84,
        "severity": "high",
        "affected_components": ["pod", "node", "cluster"],
        "possible_causes": [
            "Insufficient CPU or memory capacity across the cluster",
            "Taints on nodes without matching tolerations",
            "Node selector / affinity rules that don't match any node",
            "Resource requests larger than the biggest available node",
        ],
        "suggested_fixes": [
            "Check cluster capacity: `kubectl describe nodes` and look at Allocated resources",
            "Scale up the node pool or add a node to free capacity",
            "Verify node selector, affinities, taints, and tolerations match the nodes",
            "Reduce pod resource requests to fit the available nodes, then redeploy",
            "Enable cluster autoscaler so capacity scales automatically",
        ],
        "preventive_actions": [
            "Monitor cluster resource headroom with alerts before nodes are saturated",
            "Set accurate resource requests instead of oversized default values",
            "Define well-tested taint/toleration and affinity policies",
        ],
        "similar_patterns": ["out of capacity", "node pressure"],
        "requires_human": False,
    },
    {
        "id": "node_not_ready",
        "name": "Node Unavailable",
        "keywords": [
            "nodenotready",
            "node not ready",
            "nodeunreachable",
            "node unreachable",
            "notready",
        ],
        "regexes": [r"node\s+not\s+ready", r"node\s+unreachable"],
        "root_cause": "A Kubernetes node is not ready or unreachable",
        "confidence": 0.8,
        "severity": "critical",
        "affected_components": ["node", "cluster", "workloads"],
        "possible_causes": [
            "Node crashed, lost network, or was rebooted",
            "kubelet is down or unhealthy on the node",
            "Hardware failure, disk pressure, or OS-level issue",
            "Datacenter/provider network or availability-zone issue",
        ],
        "suggested_fixes": [
            "Check node status and conditions: `kubectl get node <node> -o yaml`",
            "Verify the node's network connectivity and that kubelet is running",
            "Restart the kubelet service or reboot the node if safe",
            "Cordon and drain the node to move workloads to healthy nodes",
            "If the node is in a dead zone, spin up a replacement node from your provider",
        ],
        "preventive_actions": [
            "Run nodes across multiple availability zones",
            "Enable node auto-replacement / cluster autoscaler",
            "Alert on NodeNotReady immediately, with pager rotation",
        ],
        "similar_patterns": ["NodeNotReady", "node restart"],
        "requires_human": True,
    },
    {
        "id": "health_check_failed",
        "name": "Health Check Failure",
        "keywords": [
            "health check",
            "liveness probe",
            "readiness probe",
            "probe failed",
            "unhealthy",
            "container_health",
            "timed out waiting for the condition",
        ],
        "regexes": [r"\w+ness\s*probe\s*failed", r"probe\s*reported\s*.*\s*failed"],
        "root_cause": "Container failed its liveness/readiness health check",
        "confidence": 0.78,
        "severity": "high",
        "affected_components": ["container", "pod", "application", "health endpoint"],
        "possible_causes": [
            "Application is slow to respond during startup or under load",
            "Health endpoint hangs, errors, or is timing out",
            "Probe timeout/period too aggressive for cold-start time",
            "Deadlock or hang in the application blocking the health handler",
        ],
        "suggested_fixes": [
            "Check the probe configuration and endpoint: try the health URL manually",
            "Look for slow dependencies (DB, cache, external APIs) blocking the health route",
            "Increase probe timeout/period or add a startup probe for slow cold starts",
            "Check recent CPU throttling or GC pauses that delay responses",
            "Restart the pod only after confirming the app can actually serve traffic",
        ],
        "preventive_actions": [
            "Use separate liveness vs readiness probes with sane thresholds",
            "Add a lightweight, dependency-free health endpoint",
            "Monitor probe success rates to catch flapping early",
        ],
        "similar_patterns": ["flapping readiness", "slow startup"],
        "requires_human": False,
    },
    {
        "id": "network_error",
        "name": "Network / Connectivity Error",
        "keywords": [
            "connection refused",
            "connection reset",
            "dial tcp",
            "timeout",
            "timed out",
            "etimedout",
            "econnrefused",
            "502 bad gateway",
            "503 service unavailable",
            "504 gateway timeout",
            "dns lookup",
            "i/o timeout",
            "no route to host",
        ],
        "regexes": [r"connect.*refused", r"no\s+such\s+host", r"lookup\s+\w+\s+on\s+\w+"],
        "root_cause": "Network or connectivity failure between services",
        "confidence": 0.76,
        "severity": "high",
        "affected_components": ["network", "service", "dependencies"],
        "possible_causes": [
            "Dependency service is down or not listening on the expected port",
            "DNS resolution failure for a service or external host",
            "Network policy / firewall / security group blocking the connection",
            "Load balancer or proxy returning 5xx upstream errors",
            "Timeout on an external call that has no timeout on the client",
        ],
        "suggested_fixes": [
            "Identify which service is unreachable and check its health/status",
            "Verify DNS and endpoints: nslookup/dig the failing hostname",
            "Check network policies, security groups, and service selectors",
            "Inspect upstream service logs and the error code (502/503/504) for hints",
            "If transient, retry the operation; if persistent, escalate to the owning team",
        ],
        "preventive_actions": [
            "Add timeouts and retries with exponential backoff to all external calls",
            "Add a circuit breaker so a failing dependency doesn't cascade",
            "Alert on DNS resolution failures and upstream 5xx rates",
        ],
        "similar_patterns": ["5xx from gateway", "DNS outage"],
        "requires_human": False,
    },
    {
        "id": "database_error",
        "name": "Database Failure",
        "keywords": [
            "operationalerror",
            "db connection",
            "too many connections",
            "deadlock",
            "connection to server",
            "database is locked",
            "psqlerror",
            "mysqldb",
            "sqlalchemy",
            "fatalextra",
            "timeout expired",
            "query timeout",
        ],
        "regexes": [r"could\s+not\s+connect\s+to\s+server", r"too\s+many\s+connections"],
        "root_cause": "Database connectivity or query failure",
        "confidence": 0.77,
        "severity": "high",
        "affected_components": ["database", "application", "connection pool"],
        "possible_causes": [
            "Connection pool exhausted under load (too many connections)",
            "Database server down, restarted, or unreachable from the app",
            "Slow or blocking queries causing lock timeouts and deadlocks",
            "Credentials rotated or revoked without updating the application",
            "Connection pool size too small for the traffic spike",
        ],
        "suggested_fixes": [
            "Check database availability and resource usage (connections, CPU, replicas)",
            "Review DB logs for lock waits, deadlocks, or connection rejection",
            "Restart the app if the pool is wedged, then let connections drain",
            "Verify DB credentials and that the app is using a secret reference",
            "Set reasonable pool max size and statement timeouts",
        ],
        "preventive_actions": [
            "Monitor connection pool saturation and slow-query latency",
            "Rotate credentials with overlap and pre-test connectivity",
            "Configure SQL statement timeouts to avoid unbounded queries",
        ],
        "similar_patterns": ["connection pool exhaustion", "lock contention"],
        "requires_human": True,
    },
    {
        "id": "config_error",
        "name": "Configuration Error",
        "keywords": [
            "configuration error",
            "missing configuration",
            "invalid config",
            "config error",
            "no such file",
            "filenotfounderror",
            "keyerror",
            "env not set",
            "secret not found",
            "bad token",
            "invalid token",
        ],
        "regexes": [r"missing\s+(env|environment|config|key)", r"no\s+such\s+file"],
        "root_cause": "Missing or invalid configuration caused the failure",
        "confidence": 0.8,
        "severity": "medium",
        "affected_components": ["configuration", "secrets", "application"],
        "possible_causes": [
            "Environment variable or config value not set in the deployed environment",
            "Config file missing from the image or mounted volume",
            "Secret/configmap outdated or missing a required key",
            "Templated config produced an invalid value after deployment",
        ],
        "suggested_fixes": [
            "Diff the deployed config against the last known-good version",
            "Confirm the required env vars/configmap/secret keys exist in the environment",
            "Redeploy with corrected configuration and clear release notes",
            "Check the container mounts: does the file/secret path actually exist?",
        ],
        "preventive_actions": [
            "Validate config at startup and fail with a clear message",
            "Run config schema checks in CI before deploy",
            "Use a config vault/secrets manager with versioning",
        ],
        "similar_patterns": ["bad deploy config", "missing secrets"],
        "requires_human": False,
    },
    {
        "id": "disk_pressure",
        "name": "Disk / Storage Pressure",
        "keywords": [
            "no space left on device",
            "disk pressure",
            "diskpressure",
            "read-only file system",
            "readonly filesystem",
            "eviction",
            "imagefs",
            "inode",
        ],
        "regexes": [r"no\s+space\s+left\s+on\s+device"],
        "root_cause": "Node or volume has run out of disk space",
        "confidence": 0.83,
        "severity": "high",
        "affected_components": ["node", "volume", "container", "storage"],
        "possible_causes": [
            "Log files, metrics, or temp files filling the filesystem",
            "Persistent volume filled by application data",
            "Too many images/layers on the node (imagefs pressure)",
            "Banished/incomplete writes on a read-only filesystem",
        ],
        "suggested_fixes": [
            "Check disk usage: `kubectl describe node` and df on the node",
            "Clear logs, orphaned images/containers, or old evicted pod data",
            "If a PV is full, increase its size or enable auto-expansion",
            "Clean up old build artifacts and metrics retention in the short term",
        ],
        "preventive_actions": [
            "Add disk usage alerts at 75/85/95%",
            "Set up log rotation on the node and in the container",
            "Enforce PV size limits and review storage growth trends",
        ],
        "similar_patterns": ["evicted pods", "read-only filesystem"],
        "requires_human": False,
    },
    {
        "id": "cpu_throttling",
        "name": "CPU Exhaustion / Throttling",
        "keywords": [
            "cpu throttled",
            "cpu throttling",
            "high cpu",
            "cpu constrained",
            "cpu_limit",
            "throttled",
        ],
        "regexes": [r"cpu\s+usage\s*[:=]\s*\d{2,3}(\.\d+)?%?"],
        "root_cause": "CPU limit reached, throttling application performance",
        "confidence": 0.74,
        "severity": "high",
        "affected_components": ["workload", "cpu", "pod"],
        "possible_causes": [
            "CPU limit too low for the actual workload demand",
            "Traffic spike or retry storm increasing CPU use",
            "Runaway loop or inefficient code path burning CPU",
            "Noisy-neighbor workloads sharing the node",
        ],
        "suggested_fixes": [
            "Review CPU usage vs. limits and raise the limit/request if consistent",
            "Identify the request path using the most CPU in profiler traces",
            "Scale horizontally to spread the load across more replicas",
            "If a loop/retry storm caused it, fix the root trigger after the spike",
        ],
        "preventive_actions": [
            "Enable HPA so replicas scale before CPU is saturated",
            "Set CPU alerts at 75% of limit for sustained intervals",
            "Profile CPU-heavy endpoints regularly as part of load testing",
        ],
        "similar_patterns": ["sustained high CPU", "noisy neighbor"],
        "requires_human": False,
    },
    {
        "id": "memory_pressure",
        "name": "High Memory Usage",
        "keywords": [
            "high memory",
            "memory usage",
            "memory_percent",
            "memory pressure",
            "memory pressure eviction",
        ],
        "regexes": [r"memory\s+usage\s*[:=]\s*\d{2,3}(\.\d+)?%?"],
        "root_cause": "Workload is consuming memory at or near its limit",
        "confidence": 0.72,
        "severity": "high",
        "affected_components": ["workload", "memory", "pod"],
        "possible_causes": [
            "Memory limit close to actual usage with no headroom",
            "Memory leak causing slow growth over time",
            "Large batch or migration job loading everything into memory",
            "Caches growing without bounds",
        ],
        "suggested_fixes": [
            "Check current memory usage vs. limit over the last hour",
            "Increase the limit only if the trend is flat; if rising, hunt for a leak",
            "Restart or roll the pods to reclaim memory immediately",
            "Inspect heap/cache sizing for the runtime in use",
        ],
        "preventive_actions": [
            "Alert at 80% of memory limit over 5 minutes",
            "Periodically test memory behavior under peak load",
            "Set cache/TTL bounds on in-memory data structures",
        ],
        "similar_patterns": ["memory growth trend", "cache bloat"],
        "requires_human": False,
    },
    {
        "id": "application_exception",
        "name": "Application Exception",
        "keywords": [
            "stacktrace",
            "traceback",
            "nullpointer",
            "indexerror",
            "typeerror",
            "valueerror",
            "attributeerror",
            "assertionerror",
            "exception",
            "failed to process",
        ],
        "regexes": [r"(Traceback|stack\s*trace)", r"(NullPointer|IllegalArgument|IndexOutOfBounds)Error"],
        "root_cause": "An unhandled application exception caused the failure",
        "confidence": 0.68,
        "severity": "medium",
        "affected_components": ["application", "service", "code"],
        "possible_causes": [
            "Unhandled exception in application code path",
            "Unexpected input shape from an upstream dependency",
            "Logic error introduced by a recent code change",
            "Missing error handling around external calls",
        ],
        "suggested_fixes": [
            "Open the stack trace and identify the failing function",
            "Correlate with the most recent deploy/commit for a likely regression (git bisect)",
            "Add a targeted fix, guard, or retry around the failing path",
            "Deploy the fix and watch the error rate return to baseline",
        ],
        "preventive_actions": [
            "Add error tracking (Sentry) to catch unhandled exceptions",
            "Expand test coverage on the failing code path",
            "Add graceful fallbacks for known upstream failure modes",
        ],
        "similar_patterns": ["unhandled exception", "regression"],
        "requires_human": False,
    },
    {
        "id": "container_failure",
        "name": "Container Exited with Error",
        "keywords": [
            "exited with code",
            "exited with error",
            "exited: 1",
            "exit status",
            "exitstatus",
            "start container",
            "container exited",
            "restartpolicy",
            "never",
        ],
        "regexes": [
            r"exit[_ ]code[_: ]*(?!137\b)[1-9]\d*",
            r"exited\s+with\s+code\s+[1-9]",
        ],
        "root_cause": "Container exited with a non-zero exit code",
        "confidence": 0.72,
        "severity": "high",
        "affected_components": ["container", "pod", "application"],
        "possible_causes": [
            "The main process failed on startup or shut down unexpectedly",
            "A crash in an initialization or import step",
            "The container was stopped by its restart policy after repeated failures",
            "Missing runtime prerequisite (dependency, mount, secret)",
        ],
        "suggested_fixes": [
            "Read the container logs to find the exact error message",
            "Run the image locally with the same command and environment to reproduce",
            "Check env vars, mounts, and secrets referenced by the entrypoint",
            "Deploy a fix, then verify the container stays up past the previous crash point",
        ],
        "preventive_actions": [
            "Log the exit code and reason at container shutdown",
            "Add readiness signals so orchestrators only route traffic to healthy pods",
            "Smoke-test image startup in CI before rolling out",
        ],
        "similar_patterns": ["crash on startup", "exited nonzero"],
        "requires_human": False,
    },
    {
        "id": "deployment_failure",
        "name": "Deployment / CI Failure",
        "keywords": [
            "build failed",
            "build error",
            "build failure",
            "deployment failed",
            "deploy failed",
            "workflow run",
            "pipeline failed",
            "job failed",
            "command exited with status",
            "ended with event 'error'",
            "check run",
            "continuous integration",
            "npm error",
            "maven build",
            "gradle build error",
        ],
        "regexes": [
            r"build\s+(failed|error|failure)",
            r"deploy(ment)?\s+(failed|error)",
            r"process\s+exited\s+with\s+code\s*[1-9]",
        ],
        "root_cause": "The deployment or CI build pipeline failed",
        "confidence": 0.78,
        "severity": "high",
        "affected_components": ["deployment", "CI/CD", "repository", "artifact"],
        "possible_causes": [
            "Compilation, test, or lint step failed in the pipeline",
            "Insufficient CI resources or a flaky test suite",
            "Failed to push or pull the build artifact/image",
            "Configuration, secrets, or credentials missing in the pipeline",
        ],
        "suggested_fixes": [
            "Open the failed pipeline step logs to locate the exact failure",
            "Re-run the pipeline once to confirm it is not a flaky transient failure",
            "Fix the failing step (tests, build, image push) and push a new commit",
            "If the failure is in a dependency, pin or update the version and retry",
        ],
        "preventive_actions": [
            "Split fast feedback (lint/tests) from slow release stages",
            "Cache dependencies and build artifacts between runs",
            "Retry flaky jobs automatically with a notification to the owning team",
        ],
        "similar_patterns": ["red build", "flaky CI", "deploy gate"],
        "requires_human": False,
    },
]


class HeuristicAnalyzer:
    """Deterministic analyzer producing the same schema as LLM providers."""

    def __init__(self, modes: Optional[List[Dict[str, Any]]] = None):
        self._modes = [_Mode(spec) for spec in (modes if modes is not None else MODES)]

    def analyze(
        self,
        incident: Any = None,
        evidence_items: Optional[List[Any]] = None,
        timeline: Optional[List[Any]] = None,
        related_incidents: Optional[List[Any]] = None,
    ) -> Dict[str, Any]:
        incident_dict = self._to_dict(incident) if incident is not None else {}
        text = self._build_text(incident_dict, evidence_items, timeline)

        mode = self._best_match(text, incident_dict.get("category", ""))
        if mode is None:
            mode = self._generic_mode(incident_dict)

        severity = self._pick_severity(mode.severity, incident_dict.get("severity", ""))
        confidence = self._clamp(mode.confidence + self._strength(text, mode) * 0.1)
        summary = self._build_summary(incident_dict, mode, evidence_items)
        risk = mode_risks.get(mode.id) or _RISK_BY_SEVERITY.get(severity, "")

        return {
            "summary": summary,
            "root_cause": mode.root_cause,
            "confidence": round(confidence, 2),
            "severity": severity,
            "affected_components": self._dedupe(mode.affected_components + self._components_from_incident(incident_dict)),
            "possible_causes": mode.possible_causes[:],
            "suggested_fixes": mode.suggested_fixes[:],
            "preventive_actions": mode.preventive_actions[:],
            "similar_patterns": mode.similar_patterns[:],
            "risk_assessment": risk,
            "estimated_resolution_time": _RESOLUTION_BY_SEVERITY.get(severity, "1-2 hours"),
            "requires_human": mode.requires_human,
            "engine": ENGINE_NAME,
        }

    def _to_dict(self, obj: Any) -> Dict[str, Any]:
        if isinstance(obj, dict):
            return obj
        render = getattr(obj, "to_dict", None)
        if callable(render):
            return render()
        return {"summary": str(obj), "description": ""}

    def _build_text(self, incident: Dict[str, Any], evidence_items: Optional[List[Any]], timeline: Optional[List[Any]]) -> str:
        parts = [
            incident.get("summary", ""),
            incident.get("description", ""),
            incident.get("category", ""),
        ]
        for ev in evidence_items or []:
            parts.append(self._evidence_to_text(ev))
        for entry in timeline or []:
            if isinstance(entry, dict):
                parts.append(str(entry.get("description", "")))
                parts.append(str(entry.get("timestamp", "")))
                parts.append(str(entry.get("event_type", "")))
            else:
                parts.append(str(entry))
        return "\n".join(p for p in parts if p).lower()

    def _evidence_to_text(self, ev: Any) -> str:
        if not isinstance(ev, dict):
            render = getattr(ev, "to_dict", None)
            if callable(render):
                ev = render()
        if not isinstance(ev, dict):
            return str(ev)
        data = ev.get("data") or {}
        source = str(ev.get("source", ""))
        chunks = [source]
        self._flatten(data, chunks)
        return "\n".join(chunks)

    def _flatten(self, value: Any, out: List[str]):
        if isinstance(value, str):
            out.append(value)
        elif isinstance(value, dict):
            for k, v in value.items():
                if k in ("logs", "events", "metadata", "metrics", "cluster_metrics"):
                    self._flatten(v, out)
                elif k in ("reason", "status", "message", "error", "exit_code", "restart_count"):
                    out.append(f"{k}={v}")
        elif isinstance(value, (list, tuple)):
            for item in value:
                self._flatten(item, out)
        else:
            out.append(str(value))

    def _best_match(self, text: str, category: str) -> Optional[_Mode]:
        best = None
        best_count = 0
        for mode in self._modes:
            count = mode.match_count(text)
            if count > best_count:
                best = mode
                best_count = count
        if best is not None and best_count > 0:
            return best
        return self._category_fallback(category)

    def _category_fallback(self, category: str) -> Optional[_Mode]:
        if not category:
            return None
        if "github" in category:
            return self._mode_by_id("deployment_failure")
        if "docker" in category:
            return self._mode_by_id("container_failure")
        if "kubernetes" in category:
            return self._mode_by_id("container_failure")
        if "prometheus" in category:
            return self._mode_by_id("cpu_throttling")
        return None

    def _mode_by_id(self, mode_id: str) -> Optional[_Mode]:
        for mode in self._modes:
            if mode.id == mode_id:
                return mode
        return None

    def _strength(self, text: str, mode: _Mode) -> float:
        count = mode.match_count(text)
        if count <= 1:
            return 0.0
        return min(0.15, (count - 1) * 0.05)

    def _clamp(self, value: float) -> float:
        return max(0.55, min(0.95, value))

    def _pick_severity(self, mode_severity: str, incident_severity: str) -> str:
        order = {"low": 0, "medium": 1, "high": 2, "critical": 3}
        if incident_severity in order and order[incident_severity] >= order.get(mode_severity, 1):
            return incident_severity
        return mode_severity

    def _components_from_incident(self, incident: Dict[str, Any]) -> List[str]:
        comps = []
        for key in ("repository", "environment", "branch", "deployment_id", "pod_name"):
            val = incident.get(key)
            if val:
                comps.append(str(val))
        return comps

    def _build_summary(self, incident: Dict[str, Any], mode: _Mode, evidence_items: Optional[List[Any]]) -> str:
        summary = incident.get("summary", "") or "incident"
        sources = self._evidence_sources(evidence_items)
        source_note = f" Evidence gathered from {', '.join(sources)}." if sources else ""
        return (
            f"{summary.strip()} was detected and analyzed. The most likely root cause is "
            f"{mode.root_cause.lower()}. Confidence is {int(mode.confidence * 100)}%. "
            f"For immediate recovery, start with the top recommended fix; follow the preventive "
            f"actions to avoid recurrence.{source_note}"
        )

    def _evidence_sources(self, evidence_items: Optional[List[Any]]) -> List[str]:
        sources = []
        for ev in evidence_items or []:
            if isinstance(ev, dict):
                src = ev.get("source")
            else:
                src = getattr(ev, "source", None)
            if src and src not in sources:
                sources.append(str(src))
        return sources

    @staticmethod
    def _dedupe(items: List[str]) -> List[str]:
        seen = set()
        result = []
        for item in items:
            key = str(item).lower()
            if key not in seen:
                seen.add(key)
                result.append(str(item))
        return result

    def _generic_mode(self, incident: Dict[str, Any]) -> _Mode:
        severity = incident.get("severity", "medium")
        return _Mode({
            "id": "generic",
            "name": "Unclassified Failure",
            "keywords": [],
            "root_cause": "Failure detected but no specific pattern matched the available evidence",
            "confidence": 0.6,
            "severity": severity if severity in _RESOLUTION_BY_SEVERITY else "medium",
            "affected_components": [],
            "possible_causes": [
                "Insufficient evidence captured to classify the failure precisely",
                "Failure may be caused by a combination of the events observed",
            ],
            "suggested_fixes": [
                "Open the incident details and review the evidence/timeline for error messages",
                "Re-run the failing workflow or redeploy the workload to test if it reproduces",
                "Collect logs around the incident timestamp and search for errors or warnings",
                "If the failure recurs, escalate with the collected evidence to the on-call engineer",
            ],
            "preventive_actions": [
                "Ensure collectors capture logs and metrics for the affected services",
                "Enable structured logging so future incidents are easier to diagnose",
            ],
            "similar_patterns": [],
            "requires_human": True,
        })


mode_risks: Dict[str, str] = {
    mode_spec["id"]: _RISK_BY_SEVERITY.get(mode_spec.get("severity", "medium"), "")
    for mode_spec in MODES
}