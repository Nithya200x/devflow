# Quickstart

## Setup
```powershell
.\scripts\setup.ps1
```

## Run
```powershell
# backend
cd backend; .\.venv\Scripts\python.exe src\app.py
# frontend
cd frontend; npm run dev
```

## Tests
```powershell
.\scripts\test.ps1
```

## Pre-push checks (run before every push)
```powershell
.\scripts\check.ps1
```

## Generate demo traffic/metrics
```powershell
# Send ~200 mixed requests to populate metrics and Grafana dashboards
.\scripts\traffic.ps1 -BaseUrl http://localhost:5000
# Or with custom count/concurrency
.\scripts\traffic.ps1 -BaseUrl http://localhost:5000 -Count 500 -Concurrency 8
```

## Seed demo data (local SQLite)
```powershell
python scripts/seed_demo.py
```

## Seed demo data (Render PostgreSQL)
```powershell
# Get the external DATABASE_URL from Render dashboard (Environment tab)
$env:DATABASE_URL = "postgresql://user:pass@host:5432/dbname"
python scripts/seed_demo.py --force
# WARNING: --force is required for non-local DBs. Never commit real DATABASE_URL.
```

## Grafana Alert Rules Provisioning
```powershell
# Generate provisioning YAML for manual Grafana setup
python scripts/provision_grafana_alerts.py --output alerts.yaml

# Apply directly via Grafana API (requires credentials)
$env:GRAFANA_URL = "https://your-grafana-instance.grafana.net"
$env:GRAFANA_API_KEY = "your-api-key"
python scripts/provision_grafana_alerts.py --apply --grafana-url $env:GRAFANA_URL --api-key $env:GRAFANA_API_KEY

# Dry run to preview changes
python scripts/provision_grafana_alerts.py --apply --grafana-url $env:GRAFANA_URL --api-key $env:GRAFANA_API_KEY --dry-run
```

## Grafana Cloud Alertmanager Setup
Set these environment variables in your backend .env or Render dashboard:
```powershell
# Use Grafana Cloud Alertmanager instead of standalone
$env:ALERTMANAGER_PROVIDER = "grafana"
$env:GRAFANA_URL = "https://your-stack.grafana.net"
$env:GRAFANA_API_KEY = "your-grafana-cloud-api-key"
# ALERTMANAGER_URL and ALERTMANAGER_WEBHOOK_SECRET still used for webhook endpoint
$env:ALERTMANAGER_WEBHOOK_SECRET = "your-webhook-secret"
```

## GitHub PAT Connection
1. Generate a Personal Access Token at https://github.com/settings/tokens
2. Select scopes: `repo` (full control), `read:org`, `read:user`, `workflow`
3. Paste token in Repositories page → GitHub Connection card
4. Click "Test Connection" then "Connect GitHub"
5. Repositories will appear for selection

POST DEPLOYMENT_FAILED event to /api/v1/orchestration/events then GET incidents.
