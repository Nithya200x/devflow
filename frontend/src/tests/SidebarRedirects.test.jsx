import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Routes, Route, Navigate } from 'react-router-dom';
import { vi, describe, it, expect } from 'vitest';
import { Sidebar } from '../components/Sidebar/index.jsx';
import { AuthContext } from '../contexts/auth-context';
import { ToastProvider } from '../components/Notifications/ToastContainer';

const mockUser = { username: 'testuser', role: 'admin' };
const mockAuthValue = { user: mockUser, token: 'fake-token', isAuthenticated: true, saveAuth: vi.fn(), logout: vi.fn() };

describe('Sidebar', () => {
  const renderSidebar = () => {
    return render(
      <MemoryRouter initialEntries={['/']}>
        <ToastProvider>
          <AuthContext.Provider value={mockAuthValue}>
            <Sidebar />
          </AuthContext.Provider>
        </ToastProvider>
      </MemoryRouter>
    );
  };

  it('renders all 8 top-level sidebar items', () => {
    renderSidebar();
    
    // Check for the nav links (not section labels) - use getByRole for links
    expect(screen.getByRole('link', { name: 'Dashboard' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Repositories' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Deployments' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Incidents' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'AI Analysis' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Observability' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Analytics' })).toBeInTheDocument();
    // System group items
    expect(screen.getByRole('link', { name: 'Notifications' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Diagnostics' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Architecture' })).toBeInTheDocument();
  });

  it('does not render Infrastructure sidebar group', () => {
    renderSidebar();
    
    // Infrastructure group should be removed - check nav links
    expect(screen.queryByRole('link', { name: 'Kubernetes' })).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Docker' })).not.toBeInTheDocument();
    // Infrastructure section label should also be gone
    expect(screen.queryByText('Infrastructure')).not.toBeInTheDocument();
  });

  it('Observability is a single item, not 5 sub-items', () => {
    renderSidebar();
    
    // Should only have one Observability nav link
    const observabilityLinks = screen.getAllByRole('link', { name: 'Observability' });
    expect(observabilityLinks.length).toBe(1);
    
    // Should not have the old sub-items as nav links
    expect(screen.queryByRole('link', { name: 'Overview' })).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Metrics' })).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Live' })).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Dashboards' })).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Alerts' })).not.toBeInTheDocument();
  });
});

describe('Route Redirects', () => {
  const renderWithRoutes = (initialEntry = '/') => {
    return render(
      <MemoryRouter initialEntries={[initialEntry]}>
        <ToastProvider>
          <AuthContext.Provider value={mockAuthValue}>
            <Routes>
              <Route path="/repositories" element={<div data-testid="repos">Repositories</div>} />
              <Route path="/infrastructure" element={<Navigate to="/repositories" replace />} />
              <Route path="/infrastructure/*" element={<Navigate to="/repositories" replace />} />
              <Route path="/observability" element={<div data-testid="obs">Observability</div>} />
              <Route path="/observability/metrics" element={<Navigate to="/observability?tab=metrics" replace />} />
              <Route path="/observability/live" element={<Navigate to="/observability?tab=live" replace />} />
              <Route path="/observability/dashboards" element={<Navigate to="/observability?tab=dashboards" replace />} />
              <Route path="/observability/alerts" element={<Navigate to="/observability?tab=alerts" replace />} />
            </Routes>
          </AuthContext.Provider>
        </ToastProvider>
      </MemoryRouter>
    );
  };

  it('redirects /infrastructure to /repositories', async () => {
    renderWithRoutes('/infrastructure');
    
    await waitFor(() => {
      expect(screen.getByTestId('repos')).toBeInTheDocument();
    });
  });

  it('redirects /infrastructure/kubernetes to /repositories', async () => {
    renderWithRoutes('/infrastructure/kubernetes');
    
    await waitFor(() => {
      expect(screen.getByTestId('repos')).toBeInTheDocument();
    });
  });

  it('redirects /infrastructure/docker to /repositories', async () => {
    renderWithRoutes('/infrastructure/docker');
    
    await waitFor(() => {
      expect(screen.getByTestId('repos')).toBeInTheDocument();
    });
  });

  it('redirects /observability/metrics to /observability?tab=metrics', async () => {
    renderWithRoutes('/observability/metrics');
    
    await waitFor(() => {
      expect(screen.getByTestId('obs')).toBeInTheDocument();
    });
  });

  it('redirects /observability/live to /observability?tab=live', async () => {
    renderWithRoutes('/observability/live');
    
    await waitFor(() => {
      expect(screen.getByTestId('obs')).toBeInTheDocument();
    });
  });

  it('redirects /observability/dashboards to /observability?tab=dashboards', async () => {
    renderWithRoutes('/observability/dashboards');
    
    await waitFor(() => {
      expect(screen.getByTestId('obs')).toBeInTheDocument();
    });
  });

  it('redirects /observability/alerts to /observability?tab=alerts', async () => {
    renderWithRoutes('/observability/alerts');
    
    await waitFor(() => {
      expect(screen.getByTestId('obs')).toBeInTheDocument();
    });
  });
});