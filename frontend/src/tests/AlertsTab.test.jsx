import { render, screen, waitFor, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi, describe, it, expect, beforeEach } from 'vitest';
import { AlertsTab } from '../pages/Observability/AlertsTab';
import * as alertmanagerService from '../services/alertmanagerService';
import { ToastProvider } from '../components/Notifications/ToastContainer';

vi.mock('../services/alertmanagerService');

const mockAmHealthNotConfigured = { status: 'not_configured', connected: false, error: 'ALERTMANAGER_URL not set' };
const mockAmHealthConnected = { status: 'healthy', connected: true, latency_ms: 50 };
const mockAlerts = [
  { alertname: 'HighCPU', status: 'firing', severity: 'critical', namespace: 'default', pod: 'pod-1', starts_at: '2026-01-15T10:00:00Z', labels: { alertname: 'HighCPU' } },
  { alertname: 'HighMemory', status: 'resolved', severity: 'warning', namespace: 'kube-system', pod: 'pod-2', starts_at: '2026-01-15T09:00:00Z', labels: { alertname: 'HighMemory' } },
];
const mockStats = { total_alerts: 10, by_severity: { critical: 3, warning: 5, info: 2 } };

describe('AlertsTab', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  const renderAlertsTab = (props = {}) => {
    return render(
      <ToastProvider>
        <AlertsTab amHealth={mockAmHealthConnected} {...props} />
      </ToastProvider>
    );
  };

  it('renders "Alertmanager Not Configured" state when amHealth is not_configured', () => {
    render(
      <ToastProvider>
        <AlertsTab amHealth={mockAmHealthNotConfigured} />
      </ToastProvider>
    );
    expect(screen.getByText('Alertmanager Not Connected')).toBeInTheDocument();
    expect(screen.getAllByText(/ALERTMANAGER_URL/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Quick setup/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /View Observability Docs/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Alertmanager Docs/i })).toBeInTheDocument();
  });

  it('renders alerts when amHealth is connected', async () => {
    alertmanagerService.getAlerts.mockResolvedValue({ alerts: mockAlerts });
    alertmanagerService.getSilences.mockResolvedValue({ silences: [] });
    alertmanagerService.getAlertHistory.mockResolvedValue({ alerts: [] });
    alertmanagerService.getAlertStats.mockResolvedValue(mockStats);

    renderAlertsTab();

    await waitFor(() => {
      expect(screen.getByText('HighCPU')).toBeInTheDocument();
      expect(screen.getByText('HighMemory')).toBeInTheDocument();
    });
  });

  it('shows loading spinner while fetching', async () => {
    let resolvePromises;
    const promise = new Promise(resolve => { resolvePromises = resolve; });
    alertmanagerService.getAlerts.mockReturnValue(promise);
    alertmanagerService.getSilences.mockReturnValue(promise);
    alertmanagerService.getAlertHistory.mockReturnValue(promise);
    alertmanagerService.getAlertStats.mockReturnValue(promise);

    renderAlertsTab();

    expect(screen.getByRole('status')).toBeInTheDocument(); // LoadingSpinner

    await act(async () => { resolvePromises({ alerts: mockAlerts }); });
  });

  it('shows error state with retry button on fetch failure', async () => {
    alertmanagerService.getAlerts.mockRejectedValue(new Error('Network error'));
    alertmanagerService.getSilences.mockRejectedValue(new Error('Network error'));
    alertmanagerService.getAlertHistory.mockRejectedValue(new Error('Network error'));
    alertmanagerService.getAlertStats.mockRejectedValue(new Error('Network error'));

    renderAlertsTab();

    await waitFor(() => {
      const networkErrorElements = screen.getAllByText(/Unable to reach the server|Network Error|Request Failed/i);
      expect(networkErrorElements.length).toBeGreaterThan(0);
      expect(screen.getByRole('button', { name: /retry/i })).toBeInTheDocument();
    });
  });

  it('filters alerts by status', async () => {
    alertmanagerService.getAlerts.mockResolvedValue({ alerts: mockAlerts });
    alertmanagerService.getSilences.mockResolvedValue({ silences: [] });
    alertmanagerService.getAlertHistory.mockResolvedValue({ alerts: [] });
    alertmanagerService.getAlertStats.mockResolvedValue(mockStats);

    renderAlertsTab();

    await waitFor(() => {
      expect(screen.getByText('HighCPU')).toBeInTheDocument();
    });

    const firingButton = screen.getByRole('button', { name: /firing/i });
    await userEvent.click(firingButton);

    await waitFor(() => {
      expect(screen.getByText('HighCPU')).toBeInTheDocument();
      expect(screen.queryByText('HighMemory')).not.toBeInTheDocument();
    });
  });

  it('switches between tabs (active, history, silences)', async () => {
    alertmanagerService.getAlerts.mockResolvedValue({ alerts: mockAlerts });
    alertmanagerService.getSilences.mockResolvedValue({ silences: [{ id: 'silence-1', matchers: [{ name: 'alertname', value: 'HighCPU' }], ends_at: '2026-01-16T10:00:00Z' }] });
    alertmanagerService.getAlertHistory.mockResolvedValue({ alerts: [] });
    alertmanagerService.getAlertStats.mockResolvedValue(mockStats);

    renderAlertsTab();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /active/i })).toBeInTheDocument();
    });

    await userEvent.click(screen.getByRole('button', { name: /silences/i }));
    await waitFor(() => {
      expect(screen.getByText(/HighCPU/i)).toBeInTheDocument();
    });
  });
});