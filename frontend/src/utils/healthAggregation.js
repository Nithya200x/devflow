export const HEALTHY_STATUSES = new Set([
  'healthy',
  'connected',
  'configured',
  'available',
  'ok',
  'up',
  'operational',
]);

export const normalizeHealth = (value) => {
  if (!value) return 'not_configured';
  const normalized = String(value).toLowerCase();
  return HEALTHY_STATUSES.has(normalized) ? 'healthy' : normalized;
};

const findResult = (diagResult, key) =>
  diagResult?.results?.find((result) => result.key === key);

export const buildServiceHealth = ({
  ghHealth,
  dockerHealth,
  k8sHealth,
  promHealth,
  grafanaHealth,
  amHealth,
  aiResult,
  diagResult,
}) => ({
  github: ghHealth?.connected ? 'healthy' : 'not_configured',
  docker: normalizeHealth(dockerHealth?.status),
  kubernetes: normalizeHealth(k8sHealth?.status),
  prometheus: normalizeHealth(promHealth?.status),
  grafana: normalizeHealth(grafanaHealth?.status),
  alertmanager: normalizeHealth(amHealth?.status),
  groq: normalizeHealth(aiResult?.status),
  backend: findResult(diagResult, 'backend')?.connected ? 'healthy' : 'unhealthy',
  database: findResult(diagResult, 'database')?.connected ? 'healthy' : 'unhealthy',
});