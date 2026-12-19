# D1 Task List

## 1. Alerts blank page
- [ ] Reproduce Alerts blank page with ALERTMANAGER_URL unset
- [ ] Find exact JavaScript exception
- [ ] Fix Alerts tab to render "Alertmanager not connected" state with setup steps and docs link
- [ ] Wrap EVERY Observability tab in ErrorBoundary
- [ ] ErrorBoundary shows "This tab failed to load" with Retry button
- [ ] Add vitest test: Alerts with not_configured API response
- [ ] Add vitest test: tab throws error, shows fallback

## 2. Sidebar and routes
- [ ] a) Observability as ONE sidebar item opening /observability with in-page tabs (Overview, Metrics, Live, Dashboards, Alerts)
- [ ] a) Remove five sub-items from sidebar
- [ ] a) Keep ?tab= deep links working
- [ ] b) Delete Infrastructure sidebar group and /infrastructure page
- [ ] b) Redirect /infrastructure* to /repositories
- [ ] c) Move Docker/Kubernetes content into repo Command Center "Infrastructure" tab
- [ ] c) ONE compact "Not connected" state with collapsible setup guide
- [ ] d) Add Docker/Kubernetes/Alertmanager health strip at top of Observability Overview
- [ ] e) Final sidebar: max 8 top-level items (Dashboard, Repositories, Deployments, Incidents, AI Analysis, Observability, Analytics, System group)
- [ ] e) Active-state highlighting for nested routes
- [ ] e) Fix breadcrumbs
- [ ] f) Delete page files and unused services (grep first)
- [ ] f) Update docs and CHANGELOG with every page deleted/merged/redirected

## 3. Incident title bug
- [ ] Fix titles: "Deployment failed: Nithya200x/devflow ()" - use deployment's environment
- [ ] If environment missing, omit parentheses entirely
- [ ] Add backend test for both cases

## 4. Dashboard card relabel
- [ ] Change "Active projects" to "Connected repositories"
- [ ] Add tooltip: "Repositories you have connected to DevFlow"
- [ ] Do NOT change the query

## 5. Old RCA rows with category "Unknown"
- [ ] Add idempotent data-fix function + test
- [ ] Reclassify from stored analysis (heuristic mode or root-cause text)
- [ ] Fallback to "Unclassified" only when truly undeterminable
- [ ] Run on local DB, paste before/after counts
- [ ] Print DATABASE_URL with password masked

## 6. Observability smoothness
- [ ] a) Tabs keep state when switching, no full-page reloads
- [ ] b) Skeleton loaders instead of blank space/spinners
- [ ] c) Polling pauses when browser tab hidden (usePolling)
- [ ] d) Metrics tab: query Prometheus for existing metric names (GET /api/v1/label/__name__/values via backend proxy)
- [ ] d) Print list of real metric names found
- [ ] d) Default queries use real series (devflow_http_requests_total, request duration histograms, process_cpu_seconds_total, process_resident_memory_bytes)
- [ ] d) Draw Recharts line charts from query_range with 15m/1h/6h/24h selector
- [ ] d) Empty state only when series truly empty
- [ ] d) Keep raw instant-query output in collapsed "Raw" section
- [ ] e) Live tab: requests, error rate, p95, active requests with auto-refreshing chart
- [ ] e) If disconnected, state exact reason
- [ ] f) Dashboards tab: link/embed Grafana dashboard; no duplicate Grafana page

## 7. Tests and build
- [ ] Run backend pytest, ruff, frontend vitest, lint, npm run build
- [ ] Paste real counts
- [ ] Add at least 6 new frontend tests across items 1, 2, 6
  - [ ] ErrorBoundary test
  - [ ] Alerts not-configured test
  - [ ] Sidebar items test
  - [ ] Redirects test
  - [ ] Tab state test
  - [ ] Metrics empty state test