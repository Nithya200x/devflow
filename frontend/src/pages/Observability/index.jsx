import { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { FiBarChart2, FiAlertTriangle, FiActivity, FiPieChart, FiMonitor, FiCpu, FiHardDrive, FiLayers } from 'react-icons/fi';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { StatusBadge } from '../../components/Common/StatusBadge';
import { getStatusColor } from '../../components/Common/statusUtils';
import * as prometheusService from '../../services/prometheusService';
import * as grafanaService from '../../services/grafanaService';
import * as alertmanagerService from '../../services/alertmanagerService';
import { MetricsTab } from './MetricsTab';
import { LiveTab } from './LiveTab';
import { DashboardsTab } from './DashboardsTab';
import { AlertsTab } from './AlertsTab';
import { ErrorBoundary } from '../../components/Common/ErrorBoundary';

const TABS = [
  { key: 'overview', label: 'Overview', icon: FiBarChart2 },
  { key: 'metrics', label: 'Metrics', icon: FiActivity },
  { key: 'live', label: 'Live', icon: FiMonitor },
  { key: 'dashboards', label: 'Dashboards', icon: FiPieChart },
  { key: 'alerts', label: 'Alerts', icon: FiAlertTriangle },
];

function HealthStrip({ promHealth, grafanaHealth, amHealth }) {
  const services = [
    { name: 'Prometheus', health: promHealth, icon: FiActivity },
    { name: 'Grafana', health: grafanaHealth, icon: FiPieChart },
    { name: 'Alertmanager', health: amHealth, icon: FiAlertTriangle },
  ];
  return (
    <div className="grid-cards" style={{ marginBottom: '1.5rem', gridTemplateColumns: 'repeat(3, 1fr)' }}>
      {services.map(s => (
        <div key={s.name} className="glass-panel" style={{ padding: '0.75rem 1rem', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <s.icon size={18} style={{ color: getStatusColor(s.health?.status) }} />
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontWeight: 600, fontSize: '0.85rem' }}>{s.name}</div>
            <StatusBadge status={s.health?.status || 'not_configured'} className="card-badge" style={{ fontSize: '0.65rem' }} />
          </div>
        </div>
      ))}
    </div>
  );
}

export default function Observability() {
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = TABS.some(t => t.key === searchParams.get('tab')) ? searchParams.get('tab') : 'overview';
  const setActiveTab = (tabKey) => setSearchParams({ tab: tabKey }, { replace: true });

  const [promHealth, setPromHealth] = useState(null);
  const [grafanaHealth, setGrafanaHealth] = useState(null);
  const [amHealth, setAmHealth] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchData = useCallback(async () => {
    try {
      const [ph, gh, ah, alertsData, statsData] = await Promise.allSettled([
        prometheusService.getPrometheusHealth(),
        grafanaService.getGrafanaHealth(),
        alertmanagerService.getAlertmanagerHealth(),
        alertmanagerService.getAlerts(),
        alertmanagerService.getAlertStats(),
      ]);
      setPromHealth(ph.status === 'fulfilled' ? ph.value : { status: 'connection_failed', connected: false, error: 'Failed to connect' });
      setGrafanaHealth(gh.status === 'fulfilled' ? gh.value : { status: 'connection_failed', connected: false, error: 'Failed to connect' });
      setAmHealth(ah.status === 'fulfilled' ? ah.value : { status: 'connection_failed', connected: false, error: 'Failed to connect' });
      setAlerts(alertsData.status === 'fulfilled' ? (alertsData.value.alerts || []) : []);
      setStats(statsData.status === 'fulfilled' ? statsData.value : null);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { (async () => { await fetchData(); })(); }, [fetchData]);

  const firingAlerts = alerts.filter(a => a.alertstate === 'firing' || a.status === 'firing');

  if (loading) return <LoadingSpinner />;
  if (error) return <NetworkError error={error} onRetry={fetchData} />;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Observability</h1>
          <p className="page-subtitle">Prometheus metrics, Grafana dashboards, Alertmanager alerts, and live metrics.</p>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          {TABS.map(tab => (
            <button
              key={tab.key}
              className={`btn ${activeTab === tab.key ? '' : 'btn-ghost'}`}
              onClick={() => setActiveTab(tab.key)}
              style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}
            >
              <tab.icon size={14} />
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      <HealthStrip promHealth={promHealth} grafanaHealth={grafanaHealth} amHealth={amHealth} />

      {activeTab === 'overview' && (
        <>
          <div className="grid-cards" style={{ marginBottom: '2.5rem' }}>
            <div className="glass-panel">
              <div className="card-header">
                <FiBarChart2 size={20} style={{ color: getStatusColor(promHealth?.status) }} />
                <h3>Prometheus</h3>
                <StatusBadge status={promHealth?.status || 'not_configured'} className="card-badge" />
              </div>
              {['healthy', 'connected', 'configured'].includes(promHealth?.status) ? (
                <div className="grid-2-cols" style={{ gap: '0.75rem' }}>
                  <div><span className="deploy-info-label">Version</span><span className="deploy-info-value text-truncate">{promHealth.version || 'N/A'}</span></div>
                  <div><span className="deploy-info-label">Latency</span><span className="deploy-info-value">{promHealth.latency_ms ? `${promHealth.latency_ms}ms` : 'N/A'}</span></div>
                </div>
              ) : (
                <p className="text-secondary" style={{ fontSize: '0.85rem' }}>{promHealth?.error || 'Set PROMETHEUS_URL to connect'}</p>
              )}
            </div>

            <div className="glass-panel">
              <div className="card-header">
                <FiPieChart size={20} style={{ color: getStatusColor(grafanaHealth?.status) }} />
                <h3>Grafana</h3>
                <StatusBadge status={grafanaHealth?.status || 'not_configured'} className="card-badge" />
              </div>
              {['healthy', 'connected', 'configured'].includes(grafanaHealth?.status) ? (
                <div className="grid-2-cols" style={{ gap: '0.75rem' }}>
                  <div><span className="deploy-info-label">Version</span><span className="deploy-info-value text-truncate">{grafanaHealth.version || 'N/A'}</span></div>
                  <div><span className="deploy-info-label">Latency</span><span className="deploy-info-value">{grafanaHealth.latency_ms ? `${grafanaHealth.latency_ms}ms` : 'N/A'}</span></div>
                </div>
              ) : (
                <p className="text-secondary" style={{ fontSize: '0.85rem' }}>{grafanaHealth?.error || 'Set GRAFANA_URL to connect'}</p>
              )}
            </div>

            <div className="glass-panel">
              <div className="card-header">
                <FiAlertTriangle size={20} style={{ color: firingAlerts.length > 0 ? '#ef4444' : getStatusColor(amHealth?.status) }} />
                <h3>Alertmanager</h3>
                <StatusBadge status={amHealth?.status || 'not_configured'} className="card-badge" />
              </div>
              {['healthy', 'connected', 'configured'].includes(amHealth?.status) ? (
                <div>
                  <div style={{ display: 'flex', gap: '1rem', marginBottom: '0.5rem' }}>
                    <span style={{ color: '#ef4444', fontWeight: 600 }}>{firingAlerts.length} firing</span>
                    <span style={{ color: 'var(--text-secondary)' }}>{stats?.total_alerts || alerts.length} total</span>
                  </div>
                  {stats?.by_severity && (
                    <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.5rem', fontSize: '0.75rem' }}>
                      {Object.entries(stats.by_severity).map(([sev, count]) => (
                        <span key={sev} style={{ display: 'flex', alignItems: 'center', gap: '0.2rem' }}>
                          <span style={{ width: 6, height: 6, borderRadius: '50%', background: sev === 'critical' ? '#ef4444' : sev === 'warning' ? '#f59e0b' : '#3b82f6' }} />
                          {sev}:{count}
                        </span>
                      ))}
                    </div>
                  )}
                  {stats?.top_alerts && stats.top_alerts.length > 0 && (
                    <div style={{ maxHeight: '3.5rem', overflow: 'hidden', fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                      {stats.top_alerts.slice(0, 3).map((a, i) => (
                        <div key={i} style={{ display: 'flex', justifyContent: 'space-between', margin: '0.1rem 0' }}>
                          <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', flex: 1 }}>{a.name}</span>
                          <span style={{ color: 'var(--text-muted)', marginLeft: '0.5rem' }}>{a.count}x</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <p className="text-secondary" style={{ fontSize: '0.85rem' }}>{amHealth?.error || 'Set ALERTMANAGER_URL to connect'}</p>
              )}
            </div>
          </div>

          <div className="grid-cards" style={{ marginBottom: '2.5rem' }}>
            <div className="glass-panel">
              <div className="card-header" style={{ marginBottom: '0.5rem' }}>
                <FiCpu size={18} style={{ color: 'var(--accent-color)' }} />
                <h3>CPU Metrics</h3>
              </div>
              <p className="text-secondary" style={{ fontSize: '0.8rem' }}>Cluster and pod CPU usage, rates, and limits</p>
            </div>
            <div className="glass-panel">
              <div className="card-header" style={{ marginBottom: '0.5rem' }}>
                <FiActivity size={18} style={{ color: 'var(--accent-color)' }} />
                <h3>Memory Metrics</h3>
              </div>
              <p className="text-secondary" style={{ fontSize: '0.8rem' }}>Working set, usage percent, and limits</p>
            </div>
            <div className="glass-panel">
              <div className="card-header" style={{ marginBottom: '0.5rem' }}>
                <FiHardDrive size={18} style={{ color: 'var(--accent-color)' }} />
                <h3>Disk Metrics</h3>
              </div>
              <p className="text-secondary" style={{ fontSize: '0.8rem' }}>Read/write rates, usage, and limits</p>
            </div>
            <div className="glass-panel">
              <div className="card-header" style={{ marginBottom: '0.5rem' }}>
                <FiLayers size={18} style={{ color: 'var(--accent-color)' }} />
                <h3>Network Metrics</h3>
              </div>
              <p className="text-secondary" style={{ fontSize: '0.8rem' }}>RX/TX bytes, packet rates, and latency</p>
            </div>
          </div>
        </>
      )}

      {activeTab === 'metrics' && (
        <ErrorBoundary fallback={(err, retry) => (
          <div className="glass-panel" style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-secondary)' }}>
            <h3 style={{ marginBottom: '0.5rem' }}>Metrics tab failed to load</h3>
            <p style={{ fontSize: '0.85rem', marginBottom: '1rem' }}>{err?.message || 'An unexpected error occurred'}</p>
            <button className="btn btn-primary btn-sm" onClick={retry}>Retry</button>
          </div>
        )}>
          <MetricsTab promHealth={promHealth} />
        </ErrorBoundary>
      )}

      {activeTab === 'live' && (
        <ErrorBoundary fallback={(err, retry) => (
          <div className="glass-panel" style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-secondary)' }}>
            <h3 style={{ marginBottom: '0.5rem' }}>Live tab failed to load</h3>
            <p style={{ fontSize: '0.85rem', marginBottom: '1rem' }}>{err?.message || 'An unexpected error occurred'}</p>
            <button className="btn btn-primary btn-sm" onClick={retry}>Retry</button>
          </div>
        )}>
          <LiveTab promHealth={promHealth} />
        </ErrorBoundary>
      )}

      {activeTab === 'dashboards' && (
        <ErrorBoundary fallback={(err, retry) => (
          <div className="glass-panel" style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-secondary)' }}>
            <h3 style={{ marginBottom: '0.5rem' }}>Dashboards tab failed to load</h3>
            <p style={{ fontSize: '0.85rem', marginBottom: '1rem' }}>{err?.message || 'An unexpected error occurred'}</p>
            <button className="btn btn-primary btn-sm" onClick={retry}>Retry</button>
          </div>
        )}>
          <DashboardsTab grafanaHealth={grafanaHealth} />
        </ErrorBoundary>
      )}

      {activeTab === 'alerts' && (
        <ErrorBoundary fallback={(err, retry) => (
          <div className="glass-panel" style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-secondary)' }}>
            <h3 style={{ marginBottom: '0.5rem' }}>Alerts tab failed to load</h3>
            <p style={{ fontSize: '0.85rem', marginBottom: '1rem' }}>{err?.message || 'An unexpected error occurred'}</p>
            <button className="btn btn-primary btn-sm" onClick={retry}>Retry</button>
          </div>
        )}>
          <AlertsTab amHealth={amHealth} alerts={alerts} stats={stats} />
        </ErrorBoundary>
      )}
    </div>
  );
}