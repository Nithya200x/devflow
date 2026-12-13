import { useState, useCallback } from 'react';
import { FiMonitor, FiExternalLink, FiRefreshCw, FiActivity, FiAlertTriangle, FiClock, FiCpu, FiCheckCircle } from 'react-icons/fi';
import { StatCard } from '../../components/Cards/StatCard';
import { usePolling } from '../../hooks/usePolling';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { getMetricsSummary } from '../../services/metricsService';
import config from '../../config/config';

export function LiveTab({ promHealth }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const dashboardUrl = config.GRAFANA_DASHBOARD_URL;

  const fetchMetrics = useCallback(async (signal) => {
    try {
      const result = await getMetricsSummary(signal ? { signal } : {});
      if (signal?.aborted) return;
      setData(result);
      setError(null);
    } catch (err) {
      if (err?.name === 'CanceledError' || err?.code === 'ERR_CANCELED' || signal?.aborted) return;
      setError(err);
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  usePolling(fetchMetrics, 30000);

  const handleRefresh = () => {
    setLoading(true);
    fetchMetrics();
  };

  const s = data || {};
  const status = s.status || 'no_data';
  const requests = s.requests || 0;
  const errorRate = s.errorRate || 0;
  const avgLatency = s.avgLatency || 0;
  const activeRequests = s.activeRequests || 0;

  const latencyMs = avgLatency > 0 ? (avgLatency * 1000).toFixed(1) : null;
  const displayLatency = latencyMs ? `${latencyMs}ms` : '—';

  let statusLabel, statusClass;
  if (status === 'healthy') {
    statusLabel = 'Active';
    statusClass = 'success';
  } else if (status === 'connected') {
    statusLabel = 'No Data';
    statusClass = 'warning';
  } else if (status === 'not_configured') {
    statusLabel = 'Not Configured';
    statusClass = 'neutral';
  } else {
    statusLabel = 'Disconnected';
    statusClass = 'danger';
  }

  if (!promHealth || !['healthy', 'connected', 'configured'].includes(promHealth?.status)) {
    return (
      <div className="glass-panel" style={{ textAlign: 'center', padding: '3rem' }}>
        <FiMonitor size={48} style={{ color: 'var(--text-secondary)', marginBottom: '1rem' }} />
        <h3 style={{ marginBottom: '0.5rem' }}>Prometheus Not Connected</h3>
        <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem' }}>
          Configure PROMETHEUS_URL, PROMETHEUS_USERNAME, and PROMETHEUS_PASSWORD in .env to view live metrics.
        </p>
      </div>
    );
  }

  return (
    <div>
      <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap', marginBottom: '1.5rem' }}>
        <span className={`badge ${statusClass}`} style={{ alignSelf: 'center' }}>
          {statusLabel}
        </span>
        <button className="btn" onClick={handleRefresh} disabled={loading}>
          <FiRefreshCw size={16} className={loading ? 'spin' : ''} /> Refresh
        </button>
        {dashboardUrl && (
          <a href={dashboardUrl} target="_blank" rel="noopener noreferrer" className="btn">
            <FiExternalLink size={16} /> Open in Grafana
          </a>
        )}
      </div>

      {loading && !data ? (
        <LoadingSpinner text="Loading metrics..." />
      ) : error ? (
        <NetworkError error={error} onRetry={fetchMetrics} />
      ) : (
        <div className="page-enter">
          <div className="stat-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
            <StatCard icon={FiActivity} label="Total Requests" value={requests.toLocaleString()} color="blue" />
            <StatCard icon={FiAlertTriangle} label="Error Rate" value={`${errorRate}%`} color={errorRate > 5 ? 'red' : 'green'} />
            <StatCard icon={FiClock} label="P95 Latency" value={displayLatency} color="violet" />
            <StatCard icon={FiCpu} label="Active Requests" value={activeRequests} color="cyan" />
          </div>

          {status === 'healthy' && (
            <div className="glass-panel" style={{ marginTop: '1rem', display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '1rem 1.25rem' }}>
              <FiCheckCircle size={18} style={{ color: 'var(--success-color)' }} />
              <div>
                <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>Metrics pipeline healthy</div>
                <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem', marginTop: '0.15rem' }}>
                  Alloy scraping active &middot; data flowing to Grafana Cloud
                </div>
              </div>
            </div>
          )}

          {status === 'no_data' && (
            <div className="glass-panel" style={{ marginTop: '1rem', textAlign: 'center', padding: '2rem' }}>
              <FiMonitor size={32} style={{ color: 'var(--text-secondary)', marginBottom: '0.75rem' }} />
              <h3 style={{ marginBottom: '0.5rem' }}>No Metrics Data</h3>
              <p style={{ color: 'var(--text-secondary)', maxWidth: '480px', margin: '0 auto', fontSize: '0.85rem' }}>
                Prometheus is connected but no application metrics have been received yet. 
                Metrics appear after the first HTTP request is processed by the backend.
              </p>
            </div>
          )}

          {dashboardUrl && (
            <div className="glass-panel" style={{ marginTop: '1rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.75rem 1.25rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <FiMonitor size={16} style={{ color: 'var(--accent-color)' }} />
                <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                  Full observability dashboard available in Grafana Cloud
                </span>
              </div>
              <a href={dashboardUrl} target="_blank" rel="noopener noreferrer" className="btn btn-sm">
                <FiExternalLink size={14} /> Open in Grafana
              </a>
            </div>
          )}
        </div>
      )}
    </div>
  );
}


