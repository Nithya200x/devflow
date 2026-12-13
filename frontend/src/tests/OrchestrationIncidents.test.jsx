import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import OrchestrationIncidents from '../pages/OrchestrationIncidents';
import { ToastProvider } from '../components/Notifications/ToastContainer';
import * as orchestrationService from '../services/orchestrationService';

vi.mock('../services/orchestrationService', () => ({
  getIncidents: vi.fn(),
  resolveIncident: vi.fn(),
}));

describe('OrchestrationIncidents page', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders incidents, filters by status/severity, and confirms resolve', async () => {
    orchestrationService.getIncidents.mockResolvedValue([
      {
        incident_id: 'INC-1001',
        summary: 'Deployment failure on api',
        severity: 'critical',
        category: 'kubernetes',
        repository: 'acme/api',
        status: 'open',
        created_at: '2026-12-12T10:00:00Z',
      },
    ]);
    orchestrationService.resolveIncident.mockResolvedValue({ incident: { incident_id: 'INC-1001', status: 'resolved' } });

    render(
      <MemoryRouter>
        <ToastProvider>
          <OrchestrationIncidents />
        </ToastProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText('INC-1001')).toBeInTheDocument();
    expect(screen.getByText('Deployment failure on api')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Filter by severity'), { target: { value: 'critical' } });
    await waitFor(() => {
      expect(orchestrationService.getIncidents).toHaveBeenCalledWith({ severity: 'critical' });
    });

    fireEvent.click(screen.getByRole('button', { name: /resolve/i }));
    expect(screen.getByText('Resolve Incident')).toBeInTheDocument();
    const dialogButtons = screen.getAllByRole('button', { name: /resolve/i });
    fireEvent.click(dialogButtons[dialogButtons.length - 1]);

    await waitFor(() => {
      expect(orchestrationService.resolveIncident).toHaveBeenCalledWith('INC-1001');
    });
  });
});
