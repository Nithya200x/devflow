# Frontend Page Audit (Verified)

## Summary table (Evidence)
| Route | Page | Status | Data state | Evidence |
|---|---|---|---|---|
| / | Dashboard | COMPLETE | HAS DATA | /api/v1/orchestration/dashboard 200 (1 active incident) |
| /projects | Projects | PARTIAL | EMPTY | /api/v1/projects 200 [] |
| /deployments | Deployments | PARTIAL | EMPTY | /api/v1/deployments?project_id=1 200 [] |
| /clusters | Clusters | PARTIAL | NOT CONFIGURED | /api/v1/kubernetes/health not_configured |
| /github | Github | PARTIAL | NOT CONFIGURED | /api/v1/github/status connected:false |
| /monitoring | Monitoring | PARTIAL | HAS DATA | prometheus/grafana healthy; alertmanager not_configured |
| /monitoring/metrics | Metrics | PARTIAL | HAS DATA | prometheus/health 200 healthy |
| /monitoring/dashboards | Dashboards | PARTIAL | HAS DATA | grafana/dashboards 200 count 15 |
| /monitoring/alerts | Alerts | PARTIAL | NOT CONFIGURED | alertmanager/health not_configured |
| /orchestration | OrchestrationDashboard | COMPLETE | HAS DATA | dashboard 200 active_incidents 1 |
| /orchestration/incidents | OrchestrationIncidents | COMPLETE | HAS DATA | incidents 200 (1 record) |
| /orchestration/ai/analyses | - | COMPLETE | HAS DATA | ai/analyses 200 (1 analysis) |
| /orchestration/history | - | PARTIAL | EMPTY | history 200 [] |
| /analytics | Analytics | PARTIAL | EMPTY | analytics 200 (all zeros) |
| /diagnostics | Diagnostics | COMPLETE | HAS DATA | diagnostics 200 |
| /repositories/:id | RepositoryCommandCenter | COMPLETE | HAS DATA | (UI) |
| /health/score | Repository health | PARTIAL | EMPTY | health/score 200 [] |

## Notes
- Prometheus and Grafana are HEALTHY (verified).
- Docker/Kubernetes/Alertmanager/GitHub not configured (verified).
- Repository health score list empty for project 1 (verified).
- AI analyses count = 1 (verified), not 50; dashboard card relabeled to "AI analyses (all time)".
- Unknown RCA category fixed to Unclassified fallback.
- seed_demo.py added.

## Top 10 viva risks
1. Empty Projects/Deployments/Analytics without seed.
2. Docker/K8s/Alertmanager not configured.
3. GitHub not connected.
4. Health scores empty.
5. Alertmanager page empty.
6. History empty.
7. Thin Projects page.
8. Deep links missing.
9. No seed data until run.
10. Docker runtime unverified.

## Unverified
- Docker compose runtime (no Docker installed).
- DB rows for INC-A8C299FB (not present in current DB; only INC-10C08AE9).
