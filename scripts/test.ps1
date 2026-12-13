$ErrorActionPreference = "Stop"
cd backend
.\.venv\Scripts\python.exe -m pytest -q
cd ..\frontend
npm run lint
npm test
npm run build
