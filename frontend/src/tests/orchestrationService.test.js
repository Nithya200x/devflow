import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import api from '../services/api';
import {
  analyzeRepository,
  getRepositoryAnalysis,
} from '../services/orchestrationService';

describe('orchestrationService repository analysis', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('analyzeRepository POSTs to the correct endpoint', async () => {
    const post = vi.spyOn(api, 'post').mockResolvedValue({
      data: {
        message: 'Repository analysis complete',
        repository: 'org/repo',
        project_id: 1,
        problems: [],
        summary: 'No problems detected.',
        confidence: 0.0,
        analysis_timestamp: '2026-01-01T00:00:00Z',
      },
    });
    const result = await analyzeRepository(1);
    expect(post).toHaveBeenCalledWith('/orchestration/ai/analyze-repository/1');
    expect(result).toEqual({
      message: 'Repository analysis complete',
      repository: 'org/repo',
      project_id: 1,
      problems: [],
      summary: 'No problems detected.',
      confidence: 0.0,
      analysis_timestamp: '2026-01-01T00:00:00Z',
    });
  });

  it('getRepositoryAnalysis GETs from the correct endpoint', async () => {
    const get = vi.spyOn(api, 'get').mockResolvedValue({
      data: {
        project_id: 1,
        repository: 'org/repo',
        incident_id: 'REPO-org-repo-123',
        summary: 'Analysis complete.',
        confidence: 0.8,
        problems: [],
        analyzed_at: '2026-01-01T00:00:00Z',
      },
    });
    const result = await getRepositoryAnalysis(1);
    expect(get).toHaveBeenCalledWith('/orchestration/ai/analyze-repository/1');
    expect(result.project_id).toBe(1);
    expect(result.repository).toBe('org/repo');
    expect(result.confidence).toBe(0.8);
  });
});
