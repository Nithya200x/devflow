# Changelog

All notable changes to DevFlow are documented here. Format: newest last.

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
