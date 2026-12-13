import { lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './contexts/AuthContext';
import { ToastProvider } from './components/Notifications/ToastContainer';
import { AppLayout } from './layouts/AppLayout';
import { LoadingSpinner } from './components/Common/LoadingSpinner';

const Login = lazy(() => import('./pages/Login'));
const Dashboard = lazy(() => import('./pages/Dashboard'));
const Projects = lazy(() => import('./pages/Projects'));
const Deployments = lazy(() => import('./pages/Deployments'));
const Clusters = lazy(() => import('./pages/Clusters'));
const Github = lazy(() => import('./pages/Github'));
const Repositories = lazy(() => import('./pages/Repositories'));
const RepositoryDetail = lazy(() => import('./pages/RepositoryDetail'));
const RepositoryDeployments = lazy(() => import('./pages/RepositoryDeployments'));
const RepositorySettings = lazy(() => import('./pages/RepositorySettings'));
const Commits = lazy(() => import('./pages/Commits'));
const PullRequests = lazy(() => import('./pages/PullRequests'));
const Branches = lazy(() => import('./pages/Branches'));
const OrchestrationDashboard = lazy(() => import('./pages/OrchestrationDashboard'));
const OrchestrationIncidents = lazy(() => import('./pages/OrchestrationIncidents'));
const IncidentDetails = lazy(() => import('./pages/IncidentDetails'));
const EvidenceViewer = lazy(() => import('./pages/EvidenceViewer'));
const TimelineViewer = lazy(() => import('./pages/TimelineViewer'));
const RootCauseAnalysis = lazy(() => import('./pages/RootCauseAnalysis'));
const Notifications = lazy(() => import('./pages/Notifications'));
const MonitoringDashboard = lazy(() => import('./pages/Monitoring'));
const PrometheusMetrics = lazy(() => import('./pages/Monitoring/Metrics'));
const GrafanaDashboards = lazy(() => import('./pages/Monitoring/Dashboards'));
const ActiveAlerts = lazy(() => import('./pages/Monitoring/Alerts'));
const GrafanaLiveDashboard = lazy(() => import('./pages/Monitoring/Live'));
const RepositoryCommandCenter = lazy(() => import('./pages/RepositoryCommandCenter'));
const Architecture = lazy(() => import('./pages/Architecture'));
const ActivityTimeline = lazy(() => import('./pages/ActivityTimeline'));
const AnalyticsDashboard = lazy(() => import('./pages/Analytics'));
const Diagnostics = lazy(() => import('./pages/Diagnostics'));
const NotFound = lazy(() => import('./pages/NotFound'));

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <Suspense fallback={<LoadingSpinner text="Loading page..." />}>
            <Routes>
              <Route path="/login" element={<Login />} />
              <Route path="/" element={<AppLayout><Dashboard /></AppLayout>} />
              <Route path="/projects" element={<Navigate to="/github/repos" replace />} />
              <Route path="/deployments" element={<AppLayout><Deployments /></AppLayout>} />
              <Route path="/clusters" element={<AppLayout><Clusters /></AppLayout>} />
              <Route path="/incidents" element={<Navigate to="/orchestration/incidents" replace />} />
              <Route path="/orchestration" element={<AppLayout><OrchestrationDashboard /></AppLayout>} />
              <Route path="/orchestration/incidents" element={<AppLayout><OrchestrationIncidents /></AppLayout>} />
              <Route path="/orchestration/incidents/:incidentId" element={<AppLayout><IncidentDetails /></AppLayout>} />
              <Route path="/orchestration/evidence/:incidentId" element={<AppLayout><EvidenceViewer /></AppLayout>} />
              <Route path="/orchestration/timeline/:incidentId" element={<AppLayout><TimelineViewer /></AppLayout>} />
              <Route path="/orchestration/root-cause" element={<AppLayout><RootCauseAnalysis /></AppLayout>} />
              <Route path="/orchestration/root-cause/:incidentId" element={<AppLayout><RootCauseAnalysis /></AppLayout>} />
              <Route path="/orchestration/notifications" element={<AppLayout><Notifications /></AppLayout>} />
              <Route path="/monitoring" element={<AppLayout><MonitoringDashboard /></AppLayout>} />
              <Route path="/monitoring/metrics" element={<AppLayout><PrometheusMetrics /></AppLayout>} />
              <Route path="/monitoring/dashboards" element={<AppLayout><GrafanaDashboards /></AppLayout>} />
              <Route path="/monitoring/alerts" element={<AppLayout><ActiveAlerts /></AppLayout>} />
              <Route path="/monitoring/live" element={<AppLayout><GrafanaLiveDashboard /></AppLayout>} />
              <Route path="/github" element={<AppLayout><Github /></AppLayout>} />
              <Route path="/github/repos" element={<AppLayout><Repositories /></AppLayout>} />
              <Route path="/github/repos/:repoId" element={<Navigate to="/repositories/:repoId?tab=overview" replace />} />
              <Route path="/github/repos/:repoId/commits" element={<AppLayout><Commits /></AppLayout>} />
              <Route path="/github/repos/:repoId/pulls" element={<AppLayout><PullRequests /></AppLayout>} />
              <Route path="/github/repos/:repoId/branches" element={<AppLayout><Branches /></AppLayout>} />
              <Route path="/github/repos/:repoId/deployments" element={<AppLayout><RepositoryDeployments /></AppLayout>} />
              <Route path="/github/repos/:repoId/settings" element={<AppLayout><RepositorySettings /></AppLayout>} />
              <Route path="/architecture" element={<AppLayout><Architecture /></AppLayout>} />
              <Route path="/activity" element={<AppLayout><ActivityTimeline /></AppLayout>} />
              <Route path="/analytics" element={<AppLayout><AnalyticsDashboard /></AppLayout>} />
              <Route path="/diagnostics" element={<AppLayout><Diagnostics /></AppLayout>} />
              <Route path="/repositories/:id" element={<AppLayout><RepositoryCommandCenter /></AppLayout>} />
              <Route path="*" element={<AppLayout><NotFound /></AppLayout>} />
            </Routes>
          </Suspense>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
