# Quickstart

## Setup
``powershell
.\scripts\setup.ps1
``n## Run
``powershell
# backend
cd backend; .\.venv\Scripts\python.exe src\app.py
# frontend
cd frontend; npm run dev
``n## Tests
``powershell
.\scripts\test.ps1
``n## Pre-push checks (run before every push)
``powershell
.\scripts\check.ps1
``n## Seed demo data
```powershell
python scripts/seed_demo.py
```
POST DEPLOYMENT_FAILED event to /api/v1/orchestration/events then GET incidents.
