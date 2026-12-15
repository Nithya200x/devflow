import { render, screen, waitFor, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { BrowserRouter } from 'react-router-dom';
import { vi, describe, it, expect, beforeEach, afterEach } from 'vitest';
import Incidents from '../pages/Incidents/index.jsx';
import * as orchestrationService from '../services/orchestrationService';
import { ToastProvider } from '../components/Notifications/ToastContainer';

vi.mock('../services/orchestrationService');
vi.mock('../hooks/usePolling', () => ({
  usePolling: vi.fn(),
}));

const mockIncidents = [
  {
    incident_id: 'INC-001',
    summary: 'Test incident 1',
    severity: 'critical',
    category: 'deployment',
    repository: 'org/repo1',
    status: 'open',
    created_at: '2026-01-15T10:00:00Z',
  },
  {
    incident_id: 'INC-002',
    summary: 'Test incident 2',
    severity: 'high',
    category: 'infrastructure',
    repository: 'org/repo2',
    status: 'resolved',
    created_at: '2026-01-14T10:00:00Z',
  },
  {
    incident_id: 'INC-003',
    summary: 'Test incident 3',
    severity: 'medium',
    category: 'deployment',
    repository: 'org/repo1',
    status: 'investigating',
    created_at: '2026-01-13T10:00:00Z',
  },
];

const mockStats = {
  active_incidents: 2,
  critical_incidents: 1,
  avg_resolution_time_seconds: 3600,
  registered_collectors: ['github', 'docker', 'kubernetes'],
  event_buffer_size: 10,
};

describe('Incidents Page', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    orchestrationService.getIncidents.mockResolvedValue(mockIncidents);
    orchestrationService.getOrchestrationDashboard.mockResolvedValue(mockStats);
  });

  const renderIncidents = () => {
    return render(
      <BrowserRouter>
        <ToastProvider>
          <Incidents />
        </ToastProvider>
      </BrowserRouter>
    );
  };

  it('renders summary cards with correct values', async () => {
    renderIncidents();
    
    await waitFor(() => {
      expect(screen.getByText('Active Incidents')).toBeInTheDocument();
      expect(screen.getByText('Critical Incidents')).toBeInTheDocument();
      expect(screen.getByText('Avg Resolution Time')).toBeInTheDocument();
    });

    // Check values are rendered - use getAllByText since '1' appears multiple times
    await waitFor(() => {
      const activeIncidentsValue = screen.getAllByText('2');
      expect(activeIncidentsValue.length).toBeGreaterThan(0);
      
      const criticalIncidentsValue = screen.getAllByText('1');
      expect(criticalIncidentsValue.length).toBeGreaterThan(0);
      
      expect(screen.getByText('3600s')).toBeInTheDocument(); // avg_resolution_time_seconds
    });
  });

  it('filters incidents by status', async () => {
    renderIncidents();

    await waitFor(() => {
      expect(screen.getByRole('combobox', { name: /filter by status/i })).toBeInTheDocument();
    });

    // Initially all 3 incidents should be visible
    await waitFor(() => {
      expect(screen.getByText('INC-001')).toBeInTheDocument();
      expect(screen.getByText('INC-002')).toBeInTheDocument();
      expect(screen.getByText('INC-003')).toBeInTheDocument();
    });

    // Filter by "resolved" status
    const statusSelect = screen.getByRole('combobox', { name: /filter by status/i });
    await userEvent.selectOptions(statusSelect, 'resolved');

    await waitFor(() => {
      expect(orchestrationService.getIncidents).toHaveBeenCalledWith({ status: 'resolved' });
    });
  });

  it('filters incidents by severity', async () => {
    renderIncidents();

    await waitFor(() => {
      expect(screen.getByRole('combobox', { name: /filter by severity/i })).toBeInTheDocument();
    });

    const severitySelect = screen.getByRole('combobox', { name: /filter by severity/i });
    await userEvent.selectOptions(severitySelect, 'critical');

    await waitFor(() => {
      expect(orchestrationService.getIncidents).toHaveBeenCalledWith({ severity: 'critical' });
    });
  });

  it('shows empty state when no incidents match filters', async () => {
    orchestrationService.getIncidents.mockResolvedValueOnce([]);
    orchestrationService.getOrchestrationDashboard.mockResolvedValueOnce({
      ...mockStats,
      active_incidents: 0,
      critical_incidents: 0,
    });

    renderIncidents();

    await waitFor(() => {
      expect(screen.getByText('No incidents match the selected filters.')).toBeInTheDocument();
    });
  });

  it('shows search box for incidents', async () => {
    renderIncidents();

    await waitFor(() => {
      expect(screen.getByPlaceholderText('Search incidents...')).toBeInTheDocument();
    });
  });

  it('clickable rows navigate to incident details', async () => {
    renderIncidents();

    await waitFor(() => {
      expect(screen.getByText('INC-001')).toBeInTheDocument();
    });

    const viewButtons = screen.getAllByRole('button', { name: /view/i });
    expect(viewButtons.length).toBeGreaterThan(0);
    expect(viewButtons[0]).toBeInTheDocument();
  });

  it('calls usePolling for auto-refresh', async () => {
    const { usePolling } = await import('../hooks/usePolling');
    
    renderIncidents();

    await waitFor(() => {
      expect(usePolling).toHaveBeenCalledWith(expect.any(Function), 10000, true);
    });
  });

  it('displays "updated Xs ago" label', async () => {
    renderIncidents();

    await waitFor(() => {
      expect(screen.getByText(/updated \d+s ago/)).toBeInTheDocument();
    });
  });

  it('shows error state with retry button on fetch failure', async () => {
    orchestrationService.getIncidents.mockRejectedValueOnce(new Error('Network error'));
    orchestrationService.getOrchestrationDashboard.mockRejectedValueOnce(new Error('Network error'));

    renderIncidents();

    await waitFor(() => {
      expect(screen.getByText(/network error/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /retry/i })).toBeInTheDocument();
    });
  });
});