# Frontend Page Audit (Static)

## Summary table
| Route | Page | Status | Data state | Note |
|---|---|---|---|---|
| / | Dashboard | COMPLETE | HAS DATA | service health cards, incidents, AI fixes |
| /projects | Projects | PARTIAL | HAS DATA | thin page, DataTable |
| /deployments | Deployments | COMPLETE | HAS DATA | list + filters |
| /clusters | Clusters | PARTIAL | NOT CONFIGURED | K8s |
| /github | Github | PARTIAL | NOT CONFIGURED | GitHub token |
| /github/repos | Repositories | PARTIAL | HAS DATA | repo list |
| /github/repos/:repoId | RepositoryDetail | PARTIAL | HAS DATA | detail |
| /github/repos/:repoId/commits | Commits | PARTIAL | HAS DATA | branch filter |
| /github/repos/:repoId/pulls | PullRequests | PARTIAL | HAS DATA | |
| /github/repos/:repoId/branches | Branches | PARTIAL | HAS DATA | |
| /github/repos/:repoId/deployments | RepositoryDeployments | COMPLETE | HAS DATA | builds |
| /github/repos/:repoId/settings | RepositorySettings | PARTIAL | HAS DATA | |
| /orchestration | OrchestrationDashboard | COMPLETE | HAS DATA | incidents metrics |
| /orchestration/incidents | OrchestrationIncidents | COMPLETE | HAS DATA | filters |
| /orchestration/incidents/:id | IncidentDetails | COMPLETE | HAS DATA | AI panel |
| /orchestration/root-cause/:id | RootCauseAnalysis | COMPLETE | HAS DATA | |
| /orchestration/notifications | Notifications | COMPLETE | HAS DATA | providers/log |
| /monitoring | Monitoring | PARTIAL | NOT CONFIGURED | prometheus |
| /monitoring/metrics | Metrics | PARTIAL | NOT CONFIGURED | charts |
| /monitoring/dashboards | Dashboards | PARTIAL | NOT CONFIGURED | grafana |
| /monitoring/alerts | Alerts | PARTIAL | NOT CONFIGURED | alertmanager |
| /monitoring/live | Live | PARTIAL | NOT CONFIGURED | |
| /architecture | Architecture | COMPLETE | HAS DATA | static |
| /activity | ActivityTimeline | PARTIAL | HAS DATA | |
| /analytics | Analytics | PARTIAL | HAS DATA | |
| /diagnostics | Diagnostics | PARTIAL | HAS DATA | |
| /repositories/:id | RepositoryCommandCenter | COMPLETE | HAS DATA | large |
| /login | Login | COMPLETE | HAS DATA | auth |
| * | NotFound | COMPLETE | EMPTY | 404 |

## Page details
- Each page under frontend/src/pages; status labels above. External deps needed: GitHub token, Docker daemon, K8s config, Prometheus/Grafana/Alertmanager URLs, Groq key, SMTP/Slack.
- Docker shows REMOTE UNAVAILABLE without DOCKER_HOST/daemon; K8s/Alertmanager NOT CONFIGURED without KUBE_CONFIG_PATH/ALERTMANAGER_URL. Only 4/7 services healthy due to missing Docker/K8s/Alertmanager.
- Repo health ~27%: scoring dimensions include tests/coverage/security etc; missing data drags score.
- AI RCA 'Unknown' category: heuristic fallback or prompt parsing when LLM unavailable; check orchestration AI service.
- Active Incidents 0 but AI Fixes 50: historical AI analyses retained even after incidents resolved; counts from AIAnalysisStore, not open incidents.
- Demo empty pages without seed data: Projects, Repositories, Incidents etc. No seed script found; minimum seed data needed.

## Top 10 problems
1. Missing external service configs make several pages empty.
2. Repository health scoring low due to missing dimensions.
3. AI RCA category Unknown fallback.
4. Misleading AI fixes count vs open incidents.
5. No seed/demo data.
6. Some pages thin (Projects 61 lines).
7. Deep links/pagination gaps.
8. Console errors possible from unconfigured services.
9. Docs mismatch vite port fixed 8081.
10. Docker unverified.

## Cross-cutting
- Duplicated repo hubs /github/repos/:id and /repositories/:id cross-linked.
- Dead service functions removed.
- RBAC enforced.

## External dependencies
- GitHub: GITHUB_TOKEN
- Docker: daemon
- K8s: kubeconfig
- Prometheus/Grafana/Alertmanager URLs
- Groq: GROQ_API_KEY
- Slack/SMTP: webhooks

## Dashboard answers
- See above.

## Unverified
- Docker runtime not available; static review only.
