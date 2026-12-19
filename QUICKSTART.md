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

## Seed demo data
```powershell
python scripts/seed_demo.py
```
POST DEPLOYMENT_FAILED event to /api/v1/orchestration/events then GET incidents.
