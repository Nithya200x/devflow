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
``n## Demo
POST DEPLOYMENT_FAILED event to /api/v1/orchestration/events then GET incidents.
