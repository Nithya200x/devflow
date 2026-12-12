# Changelog

All notable changes to DevFlow are documented here. Format: newest last.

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
