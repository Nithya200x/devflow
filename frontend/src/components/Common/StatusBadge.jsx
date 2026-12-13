import { getStatusClass, getStatusColor, getStatusLabel } from './statusUtils';

export function StatusBadge({ status, className = '', style = {} }) {
  const cls = getStatusClass(status);
  const label = getStatusLabel(status);
  const color = getStatusColor(status);
  return (
    <span className={`badge ${cls} ${className}`} style={{ ...style, color, borderColor: color }}>
      {label}
    </span>
  );
}

export function HealthStatus({ name, icon: Icon, status, detail }) {
  const dotClass = getStatusClass(status);
  const label = getStatusLabel(status);
  return (
    <div className="health-item" title={detail || label}>
      <div className={`health-dot ${dotClass}`} />
      {Icon && <Icon size={14} style={{ color: 'var(--text-secondary)', flexShrink: 0 }} />}
      <span className="health-label">{name}</span>
      <span className={`health-status ${dotClass}`}>{label}</span>
    </div>
  );
}
