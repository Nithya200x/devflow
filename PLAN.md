# DevFlow — Recovery & Hardening Plan

> Created 2026-12-12 by lead engineer. Code is the source of truth; docs get fixed to match code.
> Execution is phase-by-phase; verification gates must pass before a phase is "done".

## Current State (verified 2026-12-12)

### Environment
- Windows 11, PowerShell, Node 22.18.0, npm 11.11.1, Python 3.10.11 (`backend/.venv`).
- **Docker is NOT installed** on this machine → `docker compose up` cannot be verified here.
  Compose files are validated by reading only; manual runs are the boot path.
- npm registry connectivity is flaky (ECONNRESET, 100s+ fetches). `frontend/node_modules`
  was left corrupted by an interrupted install and has been repaired
  (`npm rebuild`, `@rolldown/binding-win32-x64-msvc`, `reselect` reinstalled).

### Git (Phase 0 done)
- `.git` was missing/corrupt → re-initialized; remote `origin = github.com/Nithya200x/devflow` fetched.
- Local tree had no history. Diff vs `origin/main`: 15 files, +5459/−72 (heuristic AI engine,
  report/, alloy config, start-alloy.ps1, RCA page edits, `database/app.db` tracked).
- Recovery strategy: `recovery-baseline` branch = snapshot of original local tree;
  `main` = full `origin/main` history + 1 commit restoring all local work
  (content-identical to `recovery-baseline`; verified `git diff recovery-baseline main` empty).
- Backup copy: `%USERPROFILE%\Desktop\Devflow_backup_20261212` (excludes node_modules/.venv/.git).
- Orphan pycs removed from disk (`jenkins_collector*.pyc`, `seed.cpython*.pyc`).
- `.gitignore` verified: covers `.venv`, `node_modules`, `*.db`, `.env` (keeps `.env.example`),
  `__pycache__/`, `*.pyc`. `database/app.db` untracked (was tracked on origin).

### Verification gates — baseline results
| Gate | Result |
|---|---|
| `pytest` (backend, 9 files) | **157 passed** (85s) |
| `npm run build` (frontend) | **OK** (911 kB chunk warning only) |
| `npm test` (vitest) | **1 passed** (StatCard) |
| `npm run lint` | **FAIL — 86 pre-existing errors** (react-hooks/set-state-in-effect etc.) → Phase 6 |
| Backend boot (`python app.py` in `backend/src`) | **OK** — `/health` 200, `POST /auth/login` 401 (validation works), Prometheus detector starts |
| `docker compose up` | **NOT RUNNABLE** (Docker absent) |
| Note | `backend/src/wsgi.py` only creates the app (gunicorn entry); manual dev run is `python app.py` |
| Note | `AI_PROVIDER` empty in `backend/.env` → heuristic-only RCA locally; Grafana URL 404s (cloud URL without path) |

## Phase Plan

- [x] **Phase 0 — Safe baseline**: backup, git restore, .gitignore, boot verification, this file.
- [x] **Phase 1 — Fix everything broken** (done 2026-12-12, commit `914480e`; gates: pytest 157 ✅, build ✅, vitest ✅, no new lint errors)
  1. `RepositoryDeployments`: `fetchBuilds` undefined → rebuild as real build/deployment history
     wired to `deploymentService`/`pipelineService`, with loading/empty/error states.
  2. `routes/analytics.py`: `EXTRACT(EPOCH...)` is Postgres-only → dialect-safe (compute in Python).
  3. `Analytics` page: hex color passed as StatCard class → color-variant mapping; drop dead `healthData`.
  4. `RepositoryCommandCenter`: guard `job.steps.map`; fix stale-closure error handling; make
     "Deploy Repository" actually deploy (via `deploymentService`, with confirm); wire or remove
     "Connect Service" buttons; fix loading phase always `0`.
  5. `RepositoryDetail`: remove duplicate "Latest Release" render.
  6. `Deployments`: null-safe log filter (`l.stage?.toLowerCase()`).
  7. `Clusters`: wire dead "Configure Kubernetes" button → docs link.
  8. `Architecture` page: fix stale tech-stack text (react-icons, not lucide-react).
  9. `OrchestrationDashboard`: severity distribution computed from open incidents only →
     compute over all incidents or relabel.
- [ ] **Phase 2 — Security hardening**: Alertmanager webhook shared secret
  (`ALERTMANAGER_WEBHOOK_SECRET`), refuse default `JWT_SECRET_KEY` in prod, frontend JWT expiry +
  login redirect, request validation via `schemas/`, RBAC on detector config/rollback/silence delete,
  `.env.example` audit.
- [ ] **Phase 3 — Unify duplicates**: orchestration incidents canonical (redirect `/incidents`,
  migrate AI panel UI, deprecate legacy API in API.md), cross-link repo hubs +
  "Open Command Center", raw `setInterval` → improved `usePolling` (pause when hidden, abort on
  unmount, no overlap), delete ~25 dead service fns + `clusterService.js` + `jenkinsService.js`,
  shared timezone util.
- [ ] **Phase 4 — Notifications**: real `NotificationProvider`s (Slack webhook + generic webhook,
  SMTP if simple) on IncidentCreated (severity ≥ threshold) / IncidentResolved; Notifications page
  (providers, enable/disable, test button, delivery log in DB); sidebar link; tests w/ mocked HTTP.
- [ ] **Phase 5 — UX**: toasts for actions, 404 page, `React.lazy` code splitting, DataTable
  sort/search/pagination (Projects, Incidents, Commits, Alerts), deep links
  (`/orchestration/root-cause/:incidentId`, `?tab=`), OrchestrationIncidents filters, Commits
  branch filter, confirm dialogs, missing sidebar links, Recharts line charts on Metrics via
  `query_range` + time-range selector.
- [ ] **Phase 6 — Tests & quality**: backend tests for untested routes/correlation/severity/AI
  queue/providers/repository_health/analytics-SQLite/webhook auth/notifications; fix test env-var
  timing; frontend tests (Login, AuthContext expiry, DataTable, usePolling, one orchestration page);
  GitHub Actions CI (pytest + lint/test/build); fix lint errors.
- [ ] **Phase 7 — Docs & report alignment**: README/API.md/DEPLOYMENT.md/DIAGRAMS.md/docs/ +
  Architecture page to match code; report truth (Postgres/SQLite, GH Actions not Jenkins, 12 event
  types / 19 classes, real collectors, real AI RCA, actual test count, detector); remove false
  claims; add `QUICKSTART.md`.

## Verification gates (run after every phase)
1. `backend`: `& .\.venv\Scripts\python.exe -m pytest tests -q` → all green.
2. `frontend`: `npm run build` OK + `npm test` green (lint gate enforced from Phase 6).
3. Boot: backend `/health` 200 + login works; frontend serves.
4. Demo: `POST /api/v1/orchestration/events` (DEPLOYMENT_FAILED) → incident → AI RCA → resolve
   → notification (from Phase 4 on).

## Risks
- **No Docker here** → compose/k8s changes can only be validated by inspection; flag for user.
- **Flaky npm network** → keep installs narrow (`--no-save` single packages), avoid `npm ci`
  wipes; `package-lock.json` must stay untouched unless a real dep change is intended.
- **Two incident systems share the `incident` table** → Phase 3 unification must not break
  legacy API consumers; keep API working, mark deprecated.
- **Background threads** (Prometheus detector, AI queue) start on import/boot → tests must stay
  deterministic; keep `TESTING` skips.
- **OneDrive folder** → file locks can flake builds/tests; prefer atomic writes.
- **86 lint errors** → fixing them touches many files; do it in Phase 6 as its own commit, small steps.
- **Report (LaTeX)** claims may contradict code → Phase 7 only, after behavior is final.

## Running the project (manual, no Docker)
```powershell
# Backend (terminal 1)
cd C:\Users\Bharath\OneDrive\Desktop\Devflow\backend\src
..\..\.venv\Scripts\python.exe app.py        # → http://localhost:5000

# Frontend (terminal 2)
cd C:\Users\Bharath\OneDrive\Desktop\Devflow\frontend
npm run dev                                   # → http://localhost:8081 (check vite config)

# Tests
cd ..\backend; .\.venv\Scripts\python.exe -m pytest tests -q
cd ..\frontend; npm test
```
