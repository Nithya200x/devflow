# Changelog

All notable changes to DevFlow are documented here. Format: newest last.

## [Phase 2] 2026-12-12 — Security hardening
- **Alertmanager webhook**: shared-secret verification via `ALERTMANAGER_WEBHOOK_SECRET`
  (header `X-DevFlow-Webhook-Secret` or `?secret=` query param, constant-time compare);
  rejects with 401 when configured and missing/wrong; warns when unset.
  `monitoring/alertmanager/alertmanager.yml` now sends `?secret=CHANGE_ME_...`.
- **JWT secret**: `create_app` refuses to start outside development/testing when
  `JWT_SECRET_KEY` is unset or the insecure default (`_enforce_strict_jwt_secret`);
  `docker-compose.prod.yml` pins `FLASK_DEBUG: "false"` so env_file cannot defeat it.
- **Frontend auth**: `decodeToken`/`isTokenExpired` helpers; AuthContext clears expired
  tokens on load, auto-logs-out every 60s when expired; `/login` redirects
  already-authenticated users to `/`.
- **Request validation**: new `backend/src/schemas/validators.py` (marshmallow 4.3.1,
  added to requirements) — `LoginSchema`, `RegisterSchema`, `DeploymentCreateSchema`,
  `OrchestrationEventSchema`, `SilenceCreateSchema`; wired into auth login/register
  (historical error messages preserved), deployments create, orchestration event
  ingest, alertmanager silence create.
- **Event ingest hardening**: missing required event constructor args now return
  400 + `required_metadata` list instead of an unhandled 500.
- **RBAC**: `utils/rbac.py::admin_required` (role == 'admin') enforced on
  deployment rollback, silence delete, detector config PATCH → 403 otherwise.
- **`.env.example`**: rewritten with comments/defaults; removed stale Jenkins vars;
  added `ALERTMANAGER_WEBHOOK_SECRET`, `ADMIN_*`, `FLASK_ENV`, `TOKEN_ENCRYPTION_SALT`;
  verified no `.env` files are tracked by git.

## [Phase 1] 2026-12-12 — Fix everything broken
- Rebuilt `RepositoryDeployments`: real deployment history via
  `deploymentService.getDeployments({project_id})` (project resolved through
  `getConnectedRepos`), status badges, expandable per-deployment logs,
  loading/empty/error states, Command Center link; removed broken `fetchBuilds`.
- `routes/analytics.py`: average deployment duration computed in Python via ORM
  query instead of Postgres-only `EXTRACT(EPOCH ...)` → works on SQLite and Postgres.
- `StatCard`: normalizes hex colors to variants (green/blue/amber/red/violet/cyan)
  and renders with the styled `stat-icon-wrap` class (was unstyled `stat-icon`);
  removed dead `healthData` from Analytics page.
- `RepositoryCommandCenter`: guarded `job.steps.map`, fixed stale-closure error
  handling (`hasLoadedRef`), added real error handling to `fetchWithLoading`,
  "Deploy Repository" now triggers `deploymentService.createDeployment` with
  confirm + notice banner + deploying state, "Connect Service" buttons link to
  the relevant setup pages, loading messages now cycle (was stuck at phase 0).
- `RepositoryDetail`: removed duplicate "Latest Release" sidebar panel.
- `Deployments`: null-safe log search filter (`l.stage?.toLowerCase()`).
- `Clusters`: dead "Configure Kubernetes" button → "View Setup Guide" linking to
  `docs/KUBERNETES_INTEGRATION.md`.
- `Architecture`: corrected tech-stack text (react-icons, not lucide-react).
- `OrchestrationDashboard`: severity distribution and failure categories now
  computed over **all** incidents instead of open-only.

## [Phase 0] 2026-12-12 — Safe baseline restored
- Backed up workspace to `%USERPROFILE%\Desktop\Devflow_backup_20261212` (no deps/.git).
- Re-initialized missing `.git`; fetched `origin` (github.com/Nithya200x/devflow).
- Compared local tree with `origin/main` (15 files, +5459/−72) before any merge.
- Created `recovery-baseline` branch (original tree snapshot) and rebuilt `main` =
  `origin/main` history + 1 commit restoring all local work (content verified identical).
- Untracked `database/app.db`; removed orphan pycs (`jenkins_collector`, `seed`).
- Verified `.gitignore` covers `.venv`, `node_modules`, `*.db`, `.env`, `__pycache__`, `*.pyc`.
- Repaired corrupted `frontend/node_modules` (interrupted npm install): `npm rebuild`,
  restored `@rolldown/binding-win32-x64-msvc` and `reselect`.
- Baseline gates: backend 157 tests pass; frontend build + 1 test pass; backend boots
  (`/health` 200); lint fails with 86 pre-existing errors (deferred to Phase 6);
  Docker unavailable on this machine.
- Added `PLAN.md` (state, phase plan, risks) and this `CHANGELOG.md`.

## Repro setup
- requirements-dev, pytest.ini, setup/test scripts, vite port 8081.
