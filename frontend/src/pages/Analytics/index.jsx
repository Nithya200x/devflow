import { useState, useEffect, useCallback, useMemo } from 'react';
import { FiTrendingUp, FiBarChart2, FiPieChart, FiActivity, FiCpu, FiHardDrive, FiAlertTriangle, FiExternalLink, FiDatabase } from 'react-icons/fi';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, AreaChart, Area } from 'recharts';
import * as analyticsService from '../../services/analyticsService';
import { StatCard } from '../../components/Cards/StatCard';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { usePolling } from '../../hooks/usePolling';


export default function AnalyticsDashboard() {
  const [data, setData] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [metricsLoading, setMetricsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [days, setDays] = useState(7);
  const [metricsStartTime] = useState(() => Date.now());
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const interval = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(interval);
  }, []);

  const fetchData = useCallback(async () => {
    try {
      const result = await analyticsService.getAnalyticsDashboard(days);
      setData(result);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [days]);

  const fetchMetrics = useCallback(async () => {
    try {
      const result = await analyticsService.getMetricsSummary();
      setMetrics(result);
    } catch (err) {
      console.warn('Metrics fetch failed:', err);
    } finally {
      setMetricsLoading(false);
    }
  }, []);

  useEffect(() => { (async () => { await fetchData(); })(); }, [fetchData]);
  useEffect(() => { (async () => { await fetchMetrics(); })(); }, [fetchMetrics]);
  
  // Poll metrics every 10s
  usePolling(fetchMetrics, 10000, true);

  const isCollectingMetrics = useMemo(() => {
    if (metricsStartTime === null) return true;
    return metricsLoading || (now - metricsStartTime < 30000 && (!metrics || metrics.requestsPerSecond === 0));
  }, [metricsLoading, now, metrics, metricsStartTime]);

  if (loading) return <LoadingSpinner />;
  if (error) return <NetworkError error={error} onRetry={fetchData} />;
  if (!data) return null;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Analytics</h1>
          <p className="page-subtitle">Historical deployment and infrastructure analytics.</p>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          {[7, 14, 30].map(d => (
            <button
              key={d}
              className={`btn ${days === d ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => { setDays(d); setLoading(true); }}
              style={{ fontSize: '0.8rem', padding: '0.4rem 0.75rem' }}
            >{d}d</button>
          ))}
        </div>
      </div>

      <div className="grid-cards stagger-children" style={{ marginBottom: '2rem' }}>
        <StatCard label="Success Rate" value={`${data.deploymentSuccessRate}%`} icon={FiTrendingUp} color="#22c55e" />
        <StatCard label="Total Deployments" value={data.totalDeployments} icon={FiBarChart2} color="#3b82f6" />
        <StatCard label="Avg Duration" value={`${data.avgDeploymentDuration}s`} icon={FiActivity} color="#f59e0b" />
        <StatCard label="Infra Health" value={`${data.infrastructureHealthScore}%`} icon={FiPieChart} color={data.infrastructureHealthScore > 50 ? '#22c55e' : '#ef4444'} />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem', marginBottom: '2rem' }}>
        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '0.9rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiBarChart2 /> Deployments Per Day
          </h3>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={data.deploymentsPerDay}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
              <XAxis dataKey="date" tick={{ fontSize: 10, fill: 'var(--text-secondary)' }} />
              <YAxis tick={{ fontSize: 10, fill: 'var(--text-secondary)' }} />
              <Tooltip contentStyle={{ background: 'var(--glass-bg)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8 }} />
              <Bar dataKey="count" fill="#3b82f6" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '0.9rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiAlertTriangle /> Incident Trends
          </h3>
          <ResponsiveContainer width="100%" height={200}>
            <AreaChart data={data.incidentTrends}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
              <XAxis dataKey="date" tick={{ fontSize: 10, fill: 'var(--text-secondary)' }} />
              <YAxis tick={{ fontSize: 10, fill: 'var(--text-secondary)' }} />
              <Tooltip contentStyle={{ background: 'var(--glass-bg)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8 }} />
              <Area type="monotone" dataKey="count" stroke="#ef4444" fill="#ef444420" />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '0.9rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiCpu /> Requests/sec
          </h3>
          {isCollectingMetrics ? (
            <div style={{ fontSize: '2rem', fontWeight: 700, color: '#3b82f6' }}>collecting data...</div>
          ) : metrics ? (
            <div style={{ fontSize: '2rem', fontWeight: 700, color: '#3b82f6' }}>{metrics.requestsPerSecond.toFixed(2)}</div>
          ) : (
            <div style={{ fontSize: '2rem', fontWeight: 700, color: '#3b82f6' }}>—</div>
          )}
          <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>req/s (5m window)</div>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '0.9rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiHardDrive /> Memory
          </h3>
          {isCollectingMetrics ? (
            <div style={{ fontSize: '2rem', fontWeight: 700, color: '#f59e0b' }}>collecting data...</div>
          ) : metrics ? (
            <div style={{ fontSize: '2rem', fontWeight: 700, color: '#f59e0b' }}>{metrics.memoryMb} MB</div>
          ) : (
            <div style={{ fontSize: '2rem', fontWeight: 700, color: '#f59e0b' }}>—</div>
          )}
          <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>resident memory</div>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '0.9rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiAlertTriangle /> Error Rate
          </h3>
          {isCollectingMetrics ? (
            <div style={{ fontSize: '2rem', fontWeight: 700, color: '#ef4444' }}>collecting data...</div>
          ) : metrics ? (
            <div style={{ fontSize: '2rem', fontWeight: 700, color: metrics.errorRate > 0 ? '#ef4444' : '#22c55e' }}>{metrics.errorRate.toFixed(2)}%</div>
          ) : (
            <div style={{ fontSize: '2rem', fontWeight: 700, color: '#22c55e' }}>—</div>
          )}
          <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>5xx / total requests</div>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '0.9rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiActivity /> Infrastructure Health Score
          </h3>
          <div style={{ fontSize: '2rem', fontWeight: 700, color: data.infrastructureHealthScore > 50 ? '#22c55e' : '#ef4444' }}>{data.infrastructureHealthScore}%</div>
          <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem', marginTop: '0.25rem' }}>
            Matches Dashboard health matrix (GitHub, Docker, K8s, Prometheus, Grafana, Alertmanager)
          </div>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem', marginBottom: '2rem' }}>
        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '0.9rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiDatabase /> Grafana Dashboards
          </h3>
          <div style={{ marginBottom: '0.75rem' }}>
            <a
              href={import.meta.env.VITE_GRAFANA_DASHBOARD_URL || import.meta.env.VITE_GRAFANA_URL}
              target="_blank"
              rel="noopener noreferrer"
              className={`btn ${!import.meta.env.VITE_GRAFANA_DASHBOARD_URL && !import.meta.env.VITE_GRAFANA_URL ? 'btn-disabled' : ''}`}
              style={{ pointerEvents: !import.meta.env.VITE_GRAFANA_DASHBOARD_URL && !import.meta.env.VITE_GRAFANA_URL ? 'none' : 'auto' }}
            >
              <FiExternalLink size={14} style={{ marginRight: '0.35rem' }} />
              Open in Grafana
            </a>
            {!import.meta.env.VITE_GRAFANA_DASHBOARD_URL && !import.meta.env.VITE_GRAFANA_URL && (
              <p style={{ color: 'var(--text-muted)', fontSize: '0.75rem', marginTop: '0.5rem' }}>
                Set VITE_GRAFANA_DASHBOARD_URL (or VITE_GRAFANA_URL) to enable
              </p>
            )}
          </div>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>
            View pre-built dashboards for HTTP metrics, system health, and deployment analytics.
          </p>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '0.9rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiActivity /> Live Metrics
          </h3>
          {metrics ? (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', fontSize: '0.85rem' }}>
              <div>
                <div style={{ color: 'var(--text-secondary)', fontSize: '0.7rem', textTransform: 'uppercase' }}>P95 Latency</div>
                <div style={{ fontWeight: 600 }}>{metrics.p95LatencyMs.toFixed(2)} ms</div>
              </div>
              <div>
                <div style={{ color: 'var(--text-secondary)', fontSize: '0.7rem', textTransform: 'uppercase' }}>Active Requests</div>
                <div style={{ fontWeight: 600 }}>{metrics.activeRequests}</div>
              </div>
              <div>
                <div style={{ color: 'var(--text-secondary)', fontSize: '0.7rem', textTransform: 'uppercase' }}>CPU Usage</div>
                <div style={{ fontWeight: 600 }}>{metrics.cpuPercent}%</div>
              </div>
              <div>
                <div style={{ color: 'var(--text-secondary)', fontSize: '0.7rem', textTransform: 'uppercase' }}>Uptime</div>
                <div style={{ fontWeight: 600 }}>{(metrics.uptimeSeconds / 3600).toFixed(1)}h</div>
              </div>
            </div>
          ) : (
            <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>collecting data...</div>
          )}
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem' }}>
        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '0.9rem', marginBottom: '1rem' }}>Top Failed Deployments</h3>
          {data.topFailedDeployments.length === 0 ? (
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>No failed deployments</p>
          ) : (
            <table style={{ width: '100%', fontSize: '0.82rem' }}>
              <thead>
                <tr>
                  <th style={{ textAlign: 'left', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}>Repository</th>
                  <th style={{ textAlign: 'right', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}>Count</th>
                </tr>
              </thead>
              <tbody>
                {data.topFailedDeployments.map((d, i) => (
                  <tr key={i}>
                    <td style={{ padding: '0.25rem 0', fontWeight: 600 }}>{d.repository}</td>
                    <td style={{ textAlign: 'right', color: '#ef4444' }}>{d.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '0.9rem', marginBottom: '1rem' }}>Top Active Repositories</h3>
          {data.topActiveRepositories.length === 0 ? (
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>No deployments yet</p>
          ) : (
            <table style={{ width: '100%', fontSize: '0.82rem' }}>
              <thead>
                <tr>
                  <th style={{ textAlign: 'left', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}>Repository</th>
                  <th style={{ textAlign: 'right', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}>Deployments</th>
                </tr>
              </thead>
              <tbody>
                {data.topActiveRepositories.map((d, i) => (
                  <tr key={i}>
                    <td style={{ padding: '0.25rem 0', fontWeight: 600 }}>{d.repository}</td>
                    <td style={{ textAlign: 'right', color: '#3b82f6' }}>{d.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
