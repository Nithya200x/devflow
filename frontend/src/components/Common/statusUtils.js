export const STATUS_LABELS = {
  healthy: 'Healthy',
  available_locally: 'Available Locally',
  connected: 'Connected',
  configured: 'Configured',
  not_configured: 'Not Configured',
  remote_unavailable: 'Remote Unavailable',
  authentication_failed: 'Auth Failed',
  connection_failed: 'Connection Failed',
  unreachable: 'Unreachable',
  remote_environment: 'Remote',
  disabled: 'Disabled',
  degraded: 'Degraded',
  service_unavailable: 'Service Unavailable',
  unknown: 'Unknown',
  offline: 'Offline',
};

const HEALTHY_STATUSES = ['healthy', 'connected', 'configured'];
const WARNING_STATUSES = ['available_locally', 'remote_environment', 'remote_unavailable', 'degraded', 'warning', 'service_unavailable'];
const ERROR_STATUSES = ['authentication_failed', 'connection_failed', 'unreachable'];

export function getStatusClass(status) {
  if (!status) return 'muted';
  if (HEALTHY_STATUSES.includes(status)) return 'online';
  if (WARNING_STATUSES.includes(status)) return 'warning';
  if (ERROR_STATUSES.includes(status) || status === 'offline') return 'offline';
  return 'muted';
}

export function getStatusColor(status) {
  const colors = {
    healthy: '#10b981', connected: '#10b981', configured: '#10b981',
    available_locally: '#0ea5e9', remote_environment: '#0ea5e9', degraded: '#f59e0b', service_unavailable: '#f59e0b',
    remote_unavailable: '#f59e0b',
    not_configured: '#6b7280', disabled: '#6b7280',
    authentication_failed: '#ef4444', connection_failed: '#ef4444', unreachable: '#ef4444',
    unknown: '#9ca3af', offline: '#9ca3af',
  };
  return colors[status] || '#9ca3af';
}

export function getStatusLabel(status) {
  return STATUS_LABELS[status] || (typeof status === 'string' ? status.charAt(0).toUpperCase() + status.slice(1) : 'Unknown');
}
