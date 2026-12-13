import { lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './contexts/AuthContext';
import { ToastProvider } from './components/Notifications/ToastContainer';
import { AppLayout } from './layouts/AppLayout';
import { LoadingSpinner } from './components/Common/LoadingSpinner';

const Login = lazy(() => import('./pages/Login'));
const Dashboard = lazy(() => import('./pages/Dashboard'));
const Deployments = lazy(() => import('./pages/Deployments'));
const Repositories = lazy(() => import('./pages/Repositories'));
const RepositoryCommandCenter = lazy(() => import('./pages/RepositoryCommandCenter'));
const Incidents = lazy(() => import('./pages/Incidents'));
const AIAnalysis = lazy(() => import('./pages/AIAnalysis'));
const Observability = lazy(() => import('./pages/Observability'));
const Infrastructure = lazy(() => import('./pages/Infrastructure'));
const AnalyticsDashboard = lazy(() => import('./pages/Analytics'));
const Notifications = lazy(() => import('./pages/Notifications'));
const Diagnostics = lazy(() => import('./pages/Diagnostics'));
const Architecture = lazy(() => import('./pages/Architecture'));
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
              <Route path="/repositories" element={<AppLayout><Repositories /></AppLayout>} />
              <Route path="/repositories/:id" element={<AppLayout><RepositoryCommandCenter /></AppLayout>} />
              <Route path="/deployments" element={<AppLayout><Deployments /></AppLayout>} />
              <Route path="/incidents" element={<AppLayout><Incidents /></AppLayout>} />
              <Route path="/ai-analysis" element={<AppLayout><AIAnalysis /></AppLayout>} />
              <Route path="/observability" element={<AppLayout><Observability /></AppLayout>} />
              <Route path="/observability/metrics" element={<Navigate to="/observability?tab=metrics" replace />} />
              <Route path="/observability/live" element={<Navigate to="/observability?tab=live" replace />} />
              <Route path="/observability/dashboards" element={<Navigate to="/observability?tab=dashboards" replace />} />
              <Route path="/observability/alerts" element={<Navigate to="/observability?tab=alerts" replace />} />
              <Route path="/infrastructure" element={<AppLayout><Infrastructure /></AppLayout>} />
              <Route path="/infrastructure/kubernetes" element={<Navigate to="/infrastructure?tab=kubernetes" replace />} />
              <Route path="/infrastructure/docker" element={<Navigate to="/infrastructure?tab=docker" replace />} />
              <Route path="/analytics" element={<AppLayout><AnalyticsDashboard /></AppLayout>} />
              <Route path="/notifications" element={<AppLayout><Notifications /></AppLayout>} />
              <Route path="/diagnostics" element={<AppLayout><Diagnostics /></AppLayout>} />
              <Route path="/architecture" element={<AppLayout><Architecture /></AppLayout>} />
              {/* Legacy redirects */}
              <Route path="/projects" element={<Navigate to="/repositories" replace />} />
              <Route path="/github/repos" element={<Navigate to="/repositories" replace />} />
              <Route path="/github/repos/:repoId" element={<Navigate to="/repositories/:repoId?tab=overview" replace />} />
              <Route path="/github/repos/:repoId/commits" element={<Navigate to="/repositories/:repoId?tab=commits" replace />} />
              <Route path="/github/repos/:repoId/pulls" element={<Navigate to="/repositories/:repoId?tab=pulls" replace />} />
              <Route path="/github/repos/:repoId/branches" element={<Navigate to="/repositories/:repoId?tab=branches" replace />} />
              <Route path="/github/repos/:repoId/deployments" element={<Navigate to="/repositories/:repoId?tab=pipeline" replace />} />
              <Route path="/github/repos/:repoId/settings" element={<Navigate to="/repositories/:repoId?tab=overview" replace />} />
              <Route path="/orchestration" element={<Navigate to="/incidents" replace />} />
              <Route path="/orchestration/incidents" element={<Navigate to="/incidents" replace />} />
              <Route path="/orchestration/incidents/:incidentId" element={<Navigate to="/incidents/:incidentId" replace />} />
              <Route path="/orchestration/root-cause" element={<Navigate to="/ai-analysis" replace />} />
              <Route path="/orchestration/root-cause/:incidentId" element={<Navigate to="/ai-analysis/:incidentId" replace />} />
              <Route path="/orchestration/notifications" element={<Navigate to="/notifications" replace />} />
              <Route path="/monitoring" element={<Navigate to="/observability" replace />} />
              <Route path="/monitoring/metrics" element={<Navigate to="/observability?tab=metrics" replace />} />
              <Route path="/monitoring/dashboards" element={<Navigate to="/observability?tab=dashboards" replace />} />
              <Route path="/monitoring/alerts" element={<Navigate to="/observability?tab=alerts" replace />} />
              <Route path="/monitoring/live" element={<Navigate to="/observability?tab=live" replace />} />
              <Route path="/clusters" element={<Navigate to="/infrastructure?tab=kubernetes" replace />} />
              <Route path="/activity" element={<Navigate to="/analytics?tab=activity" replace />} />
              <Route path="/github" element={<Navigate to="/repositories" replace />} />
              <Route path="*" element={<AppLayout><NotFound /></AppLayout>} />
            </Routes>
          </Suspense>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;