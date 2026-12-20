import { describe, it, expect } from 'vitest';
import { buildServiceHealth, HEALTHY_STATUSES } from '../utils/healthAggregation';

const diagResult = () => ({
  results: [
    { key: 'backend', connected: true, status: 'healthy' },
    { key: 'database', connected: true, status: 'healthy' },
    { key: 'github', connected: false, status: 'not_configured' },
    { key: 'docker', connected: false, status: 'not_configured' },
  ],
});

const baseInputs = {
  ghHealth: { connected: false },
  dockerHealth: { status: 'not_configured' },
  k8sHealth: { status: 'not_configured' },
  promHealth: { status: 'not_configured' },
  grafanaHealth: { status: 'not_configured' },
  amHealth: { status: 'not_configured' },
  aiResult: { status: 'not_configured' },
  diagResult: diagResult(),
};

describe('buildServiceHealth', () => {
  it('includes backend and database so a healthy platform is not reported as 0/7', () => {
    const health = buildServiceHealth(baseInputs);
    expect(health.backend).toBe('healthy');
    expect(health.database).toBe('healthy');
    expect(Object.keys(health)).toHaveLength(9);
    expect(Object.values(health).filter((status) => HEALTHY_STATUSES.has(status))).toHaveLength(2);
  });

  it('maps external service statuses and preserves non-healthy states', () => {
    const health = buildServiceHealth({
      ...baseInputs,
      ghHealth: { connected: true },
      dockerHealth: { status: 'connection_failed' },
      k8sHealth: { status: 'remote_unavailable' },
      promHealth: { status: 'healthy' },
      grafanaHealth: { status: 'not_configured' },
      amHealth: { status: 'unreachable' },
      aiResult: { status: 'connection_failed' },
    });
    expect(health.github).toBe('healthy');
    expect(health.docker).toBe('connection_failed');
    expect(health.kubernetes).toBe('remote_unavailable');
    expect(health.prometheus).toBe('healthy');
    expect(health.grafana).toBe('not_configured');
    expect(health.alertmanager).toBe('unreachable');
    expect(health.groq).toBe('connection_failed');
  });

  it('marks backend and database unhealthy when diagnostics cannot confirm them', () => {
    const health = buildServiceHealth({
      ...baseInputs,
      diagResult: { results: [] },
    });
    expect(health.backend).toBe('unhealthy');
    expect(health.database).toBe('unhealthy');
  });
});