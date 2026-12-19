# G1: Make Analytics, Live and Deployments show real values

## Checklist

- [x] 1. Metrics source: add GET /api/v1/metrics/summary (or extend the existing one) that reads from the app's OWN prometheus_client REGISTRY
- [x] 2. Analytics page cards must use that endpoint and refresh every 10s via usePolling
- [x] 3. Add "Open in Grafana" button and "Grafana dashboards" card to Analytics page
- [x] 4. Deployments page: auto-refresh every 5s while any deployment is active, live progress badge, stage-by-stage logs, "Deploy demo" button
- [x] 5. scripts/traffic.ps1: sends ~200 mixed requests for demo metrics
- [x] 6. scripts/seed_demo.py: add 8 deployments over 7 days + incidents/analytics rows
- [x] 7. Grafana dashboard JSON + scripts/start-alloy.ps1 for Grafana Alloy
- [x] 8. Run ruff, pytest, vitest, lint and build; push; confirm GitHub Actions green

## Notes
- Use gunicorn --workers 1 in render.yaml so counters are not split across workers
- Metrics must come from app's own prometheus_client REGISTRY, not Grafana Cloud
- Show "collecting data..." for first 30s, never bare 0
- Infrastructure Health Score must match Dashboard health matrix

