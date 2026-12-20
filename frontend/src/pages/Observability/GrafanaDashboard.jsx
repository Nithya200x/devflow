import { useState, useEffect, useCallback } from 'react';
import {
  FiActivity, FiAlertTriangle, FiBarChart2, FiLayers, FiShield, FiTrendingUp, FiZap,
} from 'react-icons/fi';
import * as prometheusService from '../../services/prometheusService';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { EmptyState } from '../../components/Common/EmptyState';

const PANELS = [
  {
    key: 'backend_status',
    label: 'Backend Status',
    icon: FiShield,
    promql: 'max((time() - devflow_backend_heartbeat_seconds) < bool 90)',
    unit: '',
    format: (v) => (v >= 1 ? 'Healthy' : 'Unhealthy'),
    color: (v) => (v >= 1 ? '#22c55e' : '#ef4444'),
  },
  {
    key: 'api_requests',
    label: 'API Requests',
    icon: FiActivity,
    promql: 'sum by (path) (rate(devflow_http_requests_total[5m]))',
    unit: 'req/s',
    format: (v) => Number(v).toFixed(2),
    color: () => '#22d3ee',
  },
  {
    key: 'backend_errors',
    label: 'Backend Errors',
    icon: FiAlertTriangle,
    promql: 'sum(devflow_http_errors_total)',
    unit: 'errors',
    format: (v) => Math.floor(Number(v)),
    color: (v) => (Number(v) > 0 ? '#ef4444' : '#22c55e'),
  },
  {
    key: 'avg_response_time',
    label: 'Avg Response Time',
    icon: FiBarChart2,
    promql: 'sum(rate(devflow_http_request_duration_seconds_sum[5m])) / sum(rate(devflow_http_request_duration_seconds_count[5m]))',
    unit: 's',
    format: (v) => Number(v).toFixed(3),
    color: (v) => (Number(v) > 1 ? '#ef4444' : '#22c55e'),
  },
  {
    key: 'request_rate',
    label: 'Request Rate',
    icon: FiZap,
    promql: 'sum(rate(devflow_http_requests_total[5m]))',
    unit: 'req/s',
    format: (v) => Number(v).toFixed(2),
    color: () => '#22d3ee',
  },
  {
    key: 'active_requests',
    label: 'Active Requests',
    icon: FiLayers,
    promql: 'sum(devflow_active_requests)',
    unit: 'active',
    format: (v) => Math.floor(Number(v)),
    color: () => '#a855f7',
  },
  {
    key: 'success_rate',
    label: 'Request Success Rate',
    icon: FiTrendingUp,
    promql: '100 * sum(rate(devflow_http_requests_total{http_status=~"2.."}[5m])) / sum(rate(devflow_http_requests_total[5m]))',
    unit: '%',
    format: (v) => Number(v).toFixed(1),
    color: (v) => (Number(v) >= 99 ? '#22c55e' : Number(v) >= 95 ? '#eab308' : '#ef4444'),
  },
];

const QUERY_RANGE_SECONDS = 5 * 60;

function extractLatestValue(result) {
  if (!Array.isArray(result) || result.length === 0) return null;
  // Find the series with the most recent value
  let latest = null;
  for (const series of result) {
    const values = series.values || [];
    if (values.length > 0) {
      const last = values[values.length - 1];
      const num = parseFloat(last[1]);
      if (Number.isFinite(num)) {
        if (latest === null || last[0] > latest.timestamp) {
          latest = { value: num, timestamp: last[0] };
        }
      }
    }
  }
  return latest ? latest.value : null;
}

export function GrafanaDashboard({ refreshInterval = 30000 }) {
  const [values, setValues] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchPanelData = useCallback(async () => {
    const endSec = Math.floor(Date.now() / 1000);
    const startSec = endSec - QUERY_RANGE_SECONDS;

    const results = await Promise.allSettled(
      PANELS.map((panel) =>
        prometheusService
          .queryRange(
            panel.promql,
            new Date(startSec * 1000).toISOString(),
            new Date(endSec * 1000).toISOString(),
            '15s'
          )
          .then((r) => ({ panel, data: r }))
          .catch((err) => ({ panel, error: err }))
      )
    );

    const next = {};
    let hasError = false;

    for (const result of results) {
      if (result.status === 'fulfilled') {
        const { panel, data } = result.value;
        const val = extractLatestValue(data?.data?.result);
        next[panel.key] = val;
      } else {
        hasError = true;
        next[result.reason?.panel?.key] = null;
      }
    }

    setValues(next);
    setError(hasError ? 'Some metrics unavailable' : null);
    setLoading(false);
  }, []);

  useEffect(() => {
    const init = async () => {
      await fetchPanelData();
    };
    init();
    const timer = setInterval(fetchPanelData, refreshInterval);
    return () => clearInterval(timer);
  }, [fetchPanelData, refreshInterval]);

  if (loading) return <LoadingSpinner text="Loading dashboard metrics..." />;

  return (
    <div className="grafana-dashboard">
      <div className="page-header">
        <div>
          <h1 className="page-title">Grafana Dashboard</h1>
          <p className="page-subtitle">Production metrics from Prometheus via remote-write to Grafana Cloud</p>
        </div>
        {error && (
          <span style={{ color: '#ef4444', fontSize: '0.75rem', marginLeft: '1rem' }}>{error}</span>
        )}
      </div>

      <div className="grid-cards" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: '1rem' }}>
        {PANELS.map((panel) => {
          const val = values[panel.key];
          const hasData = val !== null && val !== undefined;
          return (
            <div key={panel.key} className="glass-panel" style={{ padding: '1rem', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <panel.icon size={18} style={{ color: panel.color(hasData ? val : 0) }} />
                <h3 style={{ margin: 0, fontSize: '0.9rem', flex: 1 }}>{panel.label}</h3>
              </div>
              <div style={{ fontSize: '2rem', fontWeight: 700, color: panel.color(hasData ? val : 0) }}>
                {hasData ? panel.format(val) : '--'}
              </div>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>{panel.unit}</div>
              <div style={{ fontSize: '0.65rem', color: 'var(--text-muted)', marginTop: 'auto' }}>
                Updated {hasData ? 'live' : 'no data'}
              </div>
            </div>
          );
        })}
      </div>

      {!hasData() && (
        <EmptyState message="No metrics data available. Ensure Prometheus is configured and the backend is receiving traffic." />
      )}
    </div>
  );

  function hasData() {
    return Object.values(values).some((v) => v !== null && v !== undefined);
  }
}
