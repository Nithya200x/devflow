import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import api from '../services/api';
import { listHealthScores } from '../services/repositoryHealthService';

describe('repositoryHealthService listHealthScores passes has_evidence through', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('returns scores with has_evidence preserved for insufficient-data and healthy repos', async () => {
    const scores = [
      {
        project_id: 1,
        project_name: 'repo-a',
        full_name: 'org/repo-a',
        score: null,
        trend: 'stable',
        color: '#6b7280',
        label: 'Insufficient Data',
        has_evidence: false,
        breakdown: {},
        calculated_at: null,
      },
      {
        project_id: 2,
        project_name: 'repo-b',
        full_name: 'org/repo-b',
        score: 85,
        trend: 'improving',
        color: '#22c55e',
        label: 'Healthy',
        has_evidence: true,
        breakdown: {},
        calculated_at: '2026-01-01T00:00:00Z',
      },
    ];
    const get = vi.spyOn(api, 'get').mockResolvedValue({ data: { scores } });
    const result = await listHealthScores();
    expect(get).toHaveBeenCalledWith('/health/score');
    expect(result).toEqual({ scores });
    expect(result.scores[0].has_evidence).toBe(false);
    expect(result.scores[1].has_evidence).toBe(true);
  });

  it('returns an empty scores array when the backend has no projects', async () => {
    vi.spyOn(api, 'get').mockResolvedValue({ data: { scores: [] } });
    const result = await listHealthScores();
    expect(result).toEqual({ scores: [] });
  });
});
