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
POST DEPLOYMENT_FAILED event to /api/v1/orchestration/events then GET incidents.
