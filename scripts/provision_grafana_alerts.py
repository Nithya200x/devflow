#!/usr/bin/env python3
"""
Grafana Alert Rules Provisioning Script

This script generates Grafana alert rule provisioning configuration for DevFlow.
It can be used to:
1. Generate a YAML file for manual provisioning via Grafana API
2. Apply rules directly via Grafana HTTP API (if credentials provided)

Usage:
    python scripts/provision_grafana_alerts.py --output alerts.yaml
    python scripts/provision_grafana_alerts.py --apply --grafana-url https://your-grafana-instance --api-key YOUR_API_KEY
"""

import argparse
import os
import sys
import yaml
import requests
from typing import Dict, List, Any

# Add backend to path for config
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend", "src"))

from config.config import Config


# DevFlow-specific alert rules using verified Prometheus metric names
DEVFLOW_ALERT_RULES = [
    {
        "uid": "devflow-backend-down",
        "title": "DevFlow Backend Down",
        "condition": "B",
        "data": [
            {
                "refId": "A",
                "relativeTimeRange": {"from": 600, "to": 0},  # 10 minutes
                "datasourceUid": "${DS_PROMETHEUS}",
                "model": {
                    "expr": 'devflow_backend_heartbeat_seconds < time() - 120',
                    "intervalMs": 1000,
                    "maxDataPoints": 43200,
                    "refId": "A",
                },
            },
            {
                "refId": "B",
                "relativeTimeRange": {"from": 600, "to": 0},
                "datasourceUid": "__expr__",
                "model": {
                    "conditions": [
                        {
                            "evaluator": {"params": [1], "type": "gt"},
                            "operator": {"type": "and"},
                            "query": {"params": ["A"]},
                            "reducer": {"params": [], "type": "last"},
                            "type": "query",
                        }
                    ],
                    "refId": "B",
                    "type": "classic_conditions",
                },
            },
        ],
        "intervalSeconds": 60,
        "annotations": {
            "summary": "DevFlow backend has been down for 2 minutes",
            "description": "The DevFlow backend service is unavailable. Check Render deployment status.",
            "runbook_url": "https://github.com/Nithya200x/devflow/blob/main/docs/RUNBOOKS.md#backend-down",
        },
        "labels": {
            "severity": "critical",
            "team": "devflow",
            "service": "backend",
        },
        "noDataState": "Alerting",
        "execErrState": "Error",
        "for": "2m",
    },
    {
        "uid": "devflow-high-error-rate",
        "title": "DevFlow High Error Rate",
        "condition": "B",
        "data": [
            {
                "refId": "A",
                "relativeTimeRange": {"from": 300, "to": 0},  # 5 minutes
                "datasourceUid": "${DS_PROMETHEUS}",
                "model": {
                    "expr": 'sum(rate(devflow_http_errors_total[5m])) / sum(rate(devflow_http_requests_total[5m])) * 100',
                    "intervalMs": 1000,
                    "maxDataPoints": 43200,
                    "refId": "A",
                },
            },
            {
                "refId": "B",
                "relativeTimeRange": {"from": 300, "to": 0},
                "datasourceUid": "__expr__",
                "model": {
                    "conditions": [
                        {
                            "evaluator": {"params": [5], "type": "gt"},
                            "operator": {"type": "and"},
                            "query": {"params": ["A"]},
                            "reducer": {"params": [], "type": "last"},
                            "type": "query",
                        }
                    ],
                    "refId": "B",
                    "type": "classic_conditions",
                },
            },
        ],
        "intervalSeconds": 60,
        "annotations": {
            "summary": "DevFlow HTTP error rate above 5%",
            "description": "More than 5% of HTTP requests are returning 5xx errors over the last 5 minutes.",
            "runbook_url": "https://github.com/Nithya200x/devflow/blob/main/docs/RUNBOOKS.md#high-error-rate",
        },
        "labels": {
            "severity": "warning",
            "team": "devflow",
            "service": "backend",
        },
        "noDataState": "NoData",
        "execErrState": "Error",
        "for": "5m",
    },
    {
        "uid": "devflow-high-latency",
        "title": "DevFlow High Latency (P95)",
        "condition": "B",
        "data": [
            {
                "refId": "A",
                "relativeTimeRange": {"from": 300, "to": 0},  # 5 minutes
                "datasourceUid": "${DS_PROMETHEUS}",
                "model": {
                    "expr": 'histogram_quantile(0.95, sum(rate(devflow_http_request_duration_seconds_bucket[5m])) by (le)) * 1000',
                    "intervalMs": 1000,
                    "maxDataPoints": 43200,
                    "refId": "A",
                },
            },
            {
                "refId": "B",
                "relativeTimeRange": {"from": 300, "to": 0},
                "datasourceUid": "__expr__",
                "model": {
                    "conditions": [
                        {
                            "evaluator": {"params": [1000], "type": "gt"},
                            "operator": {"type": "and"},
                            "query": {"params": ["A"]},
                            "reducer": {"params": [], "type": "last"},
                            "type": "query",
                        }
                    ],
                    "refId": "B",
                    "type": "classic_conditions",
                },
            },
        ],
        "intervalSeconds": 60,
        "annotations": {
            "summary": "DevFlow P95 latency above 1 second",
            "description": "The 95th percentile of HTTP request latency has exceeded 1 second for 5 minutes.",
            "runbook_url": "https://github.com/Nithya200x/devflow/blob/main/docs/RUNBOOKS.md#high-latency",
        },
        "labels": {
            "severity": "warning",
            "team": "devflow",
            "service": "backend",
        },
        "noDataState": "NoData",
        "execErrState": "Error",
        "for": "5m",
    },
    {
        "uid": "devflow-high-memory",
        "title": "DevFlow High Memory Usage",
        "condition": "B",
        "data": [
            {
                "refId": "A",
                "relativeTimeRange": {"from": 300, "to": 0},
                "datasourceUid": "${DS_PROMETHEUS}",
                "model": {
                    "expr": 'process_resident_memory_bytes{job="devflow-backend"} / 1024 / 1024',
                    "intervalMs": 1000,
                    "maxDataPoints": 43200,
                    "refId": "A",
                },
            },
            {
                "refId": "B",
                "relativeTimeRange": {"from": 300, "to": 0},
                "datasourceUid": "__expr__",
                "model": {
                    "conditions": [
                        {
                            "evaluator": {"params": [400], "type": "gt"},  # 400MB threshold
                            "operator": {"type": "and"},
                            "query": {"params": ["A"]},
                            "reducer": {"params": [], "type": "last"},
                            "type": "query",
                        }
                    ],
                    "refId": "B",
                    "type": "classic_conditions",
                },
            },
        ],
        "intervalSeconds": 60,
        "annotations": {
            "summary": "DevFlow backend memory usage above 400MB",
            "description": "Process resident memory has exceeded 400MB. Consider investigating memory leaks or increasing limits.",
            "runbook_url": "https://github.com/Nithya200x/devflow/blob/main/docs/RUNBOOKS.md#high-memory",
        },
        "labels": {
            "severity": "warning",
            "team": "devflow",
            "service": "backend",
        },
        "noDataState": "NoData",
        "execErrState": "Error",
        "for": "5m",
    },
    {
        "uid": "devflow-high-cpu",
        "title": "DevFlow High CPU Usage",
        "condition": "B",
        "data": [
            {
                "refId": "A",
                "relativeTimeRange": {"from": 300, "to": 0},
                "datasourceUid": "${DS_PROMETHEUS}",
                "model": {
                    "expr": 'rate(process_cpu_seconds_total{job="devflow-backend"}[5m]) * 100',
                    "intervalMs": 1000,
                    "maxDataPoints": 43200,
                    "refId": "A",
                },
            },
            {
                "refId": "B",
                "relativeTimeRange": {"from": 300, "to": 0},
                "datasourceUid": "__expr__",
                "model": {
                    "conditions": [
                        {
                            "evaluator": {"params": [80], "type": "gt"},
                            "operator": {"type": "and"},
                            "query": {"params": ["A"]},
                            "reducer": {"params": [], "type": "last"},
                            "type": "query",
                        }
                    ],
                    "refId": "B",
                    "type": "classic_conditions",
                },
            },
        ],
        "intervalSeconds": 60,
        "annotations": {
            "summary": "DevFlow backend CPU usage above 80%",
            "description": "Process CPU usage has exceeded 80% for 5 minutes. Check for performance issues.",
            "runbook_url": "https://github.com/Nithya200x/devflow/blob/main/docs/RUNBOOKS.md#high-cpu",
        },
        "labels": {
            "severity": "warning",
            "team": "devflow",
            "service": "backend",
        },
        "noDataState": "NoData",
        "execErrState": "Error",
        "for": "5m",
    },
]


def generate_provisioning_yaml(output_path: str) -> None:
    """Generate Grafana alert rule provisioning YAML."""
    provisioning = {
        "apiVersion": 1,
        "groups": [
            {
                "name": "devflow-alerts",
                "interval": "60s",
                "rules": DEVFLOW_ALERT_RULES,
            }
        ],
    }

    with open(output_path, "w") as f:
        yaml.dump(provisioning, f, default_flow_style=False, sort_keys=False)

    print(f"Generated provisioning YAML at {output_path}")
    print("Apply via Grafana API or place in /etc/grafana/provisioning/alerting/")


def apply_via_api(grafana_url: str, api_key: str, dry_run: bool = False) -> None:
    """Apply alert rules via Grafana HTTP API."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    base_url = grafana_url.rstrip("/")

    # Check if contact point exists, create if not
    contact_point_name = "devflow-webhook"
    contact_point_uid = create_contact_point(base_url, headers, contact_point_name, dry_run)

    # Create notification policy
    create_notification_policy(base_url, headers, contact_point_uid, dry_run)

    # Create alert rules
    for rule in DEVFLOW_ALERT_RULES:
        create_alert_rule(base_url, headers, rule, dry_run)


def create_contact_point(base_url: str, headers: Dict[str, str], name: str, dry_run: bool) -> str:
    """Create or get webhook contact point."""
    # Check if contact point exists
    resp = requests.get(f"{base_url}/api/v1/provisioning/contact-points", headers=headers, timeout=10)
    if resp.status_code == 200:
        for cp in resp.json():
            if cp.get("name") == name:
                print(f"Contact point '{name}' already exists (UID: {cp.get('uid')})")
                return cp.get("uid")

    if dry_run:
        print(f"[DRY RUN] Would create contact point: {name}")
        return "dry-run-uid"

    contact_point = {
        "name": name,
        "type": "webhook",
        "settings": {
            "url": f"{os.getenv('DEVFLOW_BACKEND_URL', 'https://devflow-ops.vercel.app')}/api/v1/webhooks/alertmanager",
            "httpMethod": "POST",
        },
    }
    if os.getenv("ALERTMANAGER_WEBHOOK_SECRET"):
        contact_point["settings"]["secret"] = os.getenv("ALERTMANAGER_WEBHOOK_SECRET")

    resp = requests.post(
        f"{base_url}/api/v1/provisioning/contact-points",
        headers=headers,
        json=contact_point,
        timeout=10,
    )
    if resp.status_code in (200, 201):
        uid = resp.json().get("uid")
        print(f"Created contact point '{name}' (UID: {uid})")
        return uid
    else:
        print(f"Failed to create contact point: {resp.status_code} - {resp.text}")
        return ""


def create_notification_policy(base_url: str, headers: Dict[str, str], contact_point_uid: str, dry_run: bool) -> None:
    """Create notification policy routing DevFlow alerts to the webhook."""
    if dry_run:
        print("[DRY RUN] Would create notification policy")
        return

    policy = {
        "receiver": contact_point_uid,
        "group_by": ["alertname", "namespace"],
        "group_wait": "30s",
        "group_interval": "5m",
        "repeat_interval": "4h",
        "routes": [
            {
                "receiver": contact_point_uid,
                "matchers": [{"name": "team", "value": "devflow", "type": "="}],
                "continue": False,
            }
        ],
    }

    resp = requests.put(
        f"{base_url}/api/v1/provisioning/policies",
        headers=headers,
        json=policy,
        timeout=10,
    )
    if resp.status_code in (200, 201):
        print("Created notification policy for DevFlow alerts")
    else:
        print(f"Failed to create notification policy: {resp.status_code} - {resp.text}")


def create_alert_rule(base_url: str, headers: Dict[str, str], rule: Dict[str, Any], dry_run: bool) -> None:
    """Create or update an alert rule."""
    if dry_run:
        print(f"[DRY RUN] Would create alert rule: {rule['title']} (UID: {rule['uid']})")
        return

    # Check if rule exists
    resp = requests.get(f"{base_url}/api/v1/provisioning/alert-rules/{rule['uid']}", headers=headers, timeout=10)
    method = "PUT" if resp.status_code == 200 else "POST"
    url = f"{base_url}/api/v1/provisioning/alert-rules" + (f"/{rule['uid']}" if method == "PUT" else "")

    # Convert rule to Grafana API format
    rule_payload = {
        "uid": rule["uid"],
        "title": rule["title"],
        "condition": rule["condition"],
        "data": rule["data"],
        "intervalSeconds": rule["intervalSeconds"],
        "annotations": rule["annotations"],
        "labels": rule["labels"],
        "noDataState": rule.get("noDataState", "NoData"),
        "execErrState": rule.get("execErrState", "Error"),
        "for": rule.get("for", "1m"),
    }

    resp = requests.request(method, url, headers=headers, json=rule_payload, timeout=10)
    if resp.status_code in (200, 201):
        print(f"{'Updated' if method == 'PUT' else 'Created'} alert rule: {rule['title']}")
    else:
        print(f"Failed to {'update' if method == 'PUT' else 'create'} alert rule '{rule['title']}': {resp.status_code} - {resp.text}")


def main():
    parser = argparse.ArgumentParser(description="Provision Grafana alert rules for DevFlow")
    parser.add_argument("--output", help="Output YAML file path")
    parser.add_argument("--apply", action="store_true", help="Apply rules via Grafana API")
    parser.add_argument("--grafana-url", help="Grafana URL (for --apply)")
    parser.add_argument("--api-key", help="Grafana API key (for --apply)")
    parser.add_argument("--dry-run", action="store_true", help="Simulate API calls without making changes")
    args = parser.parse_args()

    if args.output:
        generate_provisioning_yaml(args.output)

    if args.apply:
        if not args.grafana_url or not args.api_key:
            print("Error: --grafana-url and --api-key required for --apply")
            sys.exit(1)
        apply_via_api(args.grafana_url, args.api_key, args.dry_run)


if __name__ == "__main__":
    main()
