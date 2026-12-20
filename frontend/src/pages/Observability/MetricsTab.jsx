import { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  FiCpu, FiActivity, FiHardDrive, FiLayers,
  FiAlertTriangle, FiRefreshCw, FiBarChart2, FiServer, FiTrendingUp,
} from 'react-icons/fi';
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
} from 'recharts';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { EmptyState } from '../../components/Common/EmptyState';
import * as prometheusService from '../../services/prometheusService';
import { formatTime } from '../../utils/helpers';

const METRIC_TABS = [
  { key: 'cpu', label: 'CPU', icon: FiCpu, promql: 'rate(process_cpu_seconds_total[5m]) * 100', unit: '%' },
  { key: 'memory', label: 'Memory', icon: FiActivity, promql: 'process_resident_memory_bytes / 1024 / 1024', unit: 'MB' },
  { key: 'disk', label: 'Disk', icon: FiHardDrive, promql: 'node_filesystem_avail_bytes / 1024 / 1024 / 1024', unit: 'GB' },
  { key: 'network', label: 'Network', icon: FiLayers, promql: 'rate(devflow_http_requests_total[5m])', unit: 'req/s' },
  { key: 'deployment', label: 'Deployments', icon: FiServer, promql: 'kube_deployment_status_replicas_available', unit: 'replicas' },
  { key: 'error', label: 'Error Rate', icon: FiAlertTriangle, promql: 'rate(devflow_http_errors_total[5m])', unit: 'err/s' },
  { key: 'latency', label: 'Latency', icon: FiBarChart2, promql: 'histogram_quantile(0.95, rate(devflow_http_request_duration_seconds_bucket[5m]))', unit: 's' },
];

const TIME_RANGES = [
  { key: '15m', label: '15m', seconds: 15 * 60, step: '15s' },
  { key: '1h', label: '1h', seconds: 60 * 60, step: '30s' },
  { key: '6h', label: '6h', seconds: 6 * 60 * 60, step: '2m' },
  { key: '24h', label: '24h', seconds: 24 * 60 * 60, step: '5m' },
];

function extractSeries(rangeResult) {
  const series = rangeResult?.data?.result?.[0]?.values;
  if (!Array.isArray(series)) return [];
  return series
    .map(([ts, val]) => {
      const num = parseFloat(val);
      return Number.isFinite(num)
        ? { time: formatTime(ts * 1000), value: Number(num.toFixed(4)) }
        : null;
    })
    .filter(Boolean);
}

export function MetricsTab({ promHealth }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const [activeTab, setActiveTab] = useState(searchParams.get('type') || 'cpu');
  const [timeRange, setTimeRange] = useState(searchParams.get('range') || '1h');
  const [metrics, setMetrics] = useState(null);
  const [chartData, setChartData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [namespace, setNamespace] = useState('');
  const [pod, setPod] = useState('');

  const currentTabMeta = METRIC_TABS.find((t) => t.key === activeTab) || METRIC_TABS[0];
  const currentRangeMeta = TIME_RANGES.find((r) => r.key === timeRange) || TIME_RANGES[1];

  const fetchMetrics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = {};
      if (namespace) params.namespace = namespace;
      if (pod) params.pod = pod;

      const endSec = Math.floor(Date.now() / 1000);
      const startSec = endSec - currentRangeMeta.seconds;

      const fetchInstant = () => {
        switch (activeTab) {
          case 'cpu': return prometheusService.getCPUMetrics(params);
          case 'memory': return prometheusService.getMemoryMetrics(params);
          case 'disk': return prometheusService.getDiskMetrics(params);
          case 'network': return prometheusService.getNetworkMetrics(params);
          case 'deployment': return prometheusService.getDeploymentMetrics(params);
          case 'error': return prometheusService.getErrorRate(params);
          case 'latency': return prometheusService.getLatency(params);
          default: return prometheusService.getCPUMetrics(params);
        }
      };

      const [instantData, rangeData] = await Promise.all([
        fetchInstant(),
        prometheusService.queryRange(
          currentTabMeta.promql,
          new Date(startSec * 1000).toISOString(),
          new Date(endSec * 1000).toISOString(),
          currentRangeMeta.step
        ).catch(() => null),
      ]);

      setMetrics(instantData);
      setChartData(extractSeries(rangeData));
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [activeTab, namespace, pod, currentTabMeta.promql, currentRangeMeta.seconds, currentRangeMeta.step]);

  useEffect(() => { (async () => { await fetchMetrics(); })(); }, [fetchMetrics]);

  if (!promHealth || !['healthy', 'connected', 'configured'].includes(promHealth?.status)) {
    return (
      <div className="glass-panel" style={{ textAlign: 'center', padding: '3rem' }}>
        <FiCpu size={48} style={{ color: 'var(--text-secondary)', marginBottom: '1rem' }} />
        <h3 style={{ marginBottom: '0.5rem' }}>Prometheus Not Connected</h3>
        <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem' }}>
          Configure PROMETHEUS_URL, PROMETHEUS_USERNAME, and PROMETHEUS_PASSWORD in .env to view metrics.
        </p>
      </div>
    );
  }

  return (
    <div>
      <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap', marginBottom: '1.5rem' }}>
        {TIME_RANGES.map((r) => (
          <button
            key={r.key}
            className={`btn btn-sm ${timeRange === r.key ? 'btn-primary' : 'btn-secondary'}`}
            onClick={() => {
              setTimeRange(r.key);
              setSearchParams({ type: activeTab, range: r.key }, { replace: true });
            }}
          >
            {r.label}
          </button>
        ))}
        <button className="btn" onClick={fetchMetrics} disabled={loading}>
          <FiRefreshCw size={16} className={loading ? 'spin' : ''} /> Refresh
        </button>
      </div>

      <div className="tabs" style={{ marginBottom: '1.5rem' }}>
        {METRIC_TABS.map(tab => (
          <button key={tab.key}
            className={`tab ${activeTab === tab.key ? 'active' : ''}`}
            onClick={() => { setActiveTab(tab.key); setSearchParams({ type: tab.key, range: timeRange }, { replace: true }); }}>
            <tab.icon size={16} /> {tab.label}
          </button>
        ))}
      </div>

      <div className="glass-panel" style={{ marginBottom: '1.5rem' }}>
        <div style={{ display: 'flex', gap: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
          <div>
            <label className="deploy-info-label" style={{ display: 'block', marginBottom: '0.25rem' }}>Namespace</label>
            <input className="input" type="text" placeholder="default" value={namespace}
              onChange={e => setNamespace(e.target.value)} style={{ padding: '0.4rem 0.75rem', width: '200px' }} />
          </div>
          <div>
            <label className="deploy-info-label" style={{ display: 'block', marginBottom: '0.25rem' }}>Pod</label>
            <input className="input" type="text" placeholder="Optional" value={pod}
              onChange={e => setPod(e.target.value)} style={{ padding: '0.4rem 0.75rem', width: '200px' }} />
          </div>
          <button className="btn" onClick={fetchMetrics} style={{ marginTop: '1.2rem' }}>Filter</button>
        </div>
      </div>

      {loading ? <LoadingSpinner /> : error ? <NetworkError error={error} onRetry={fetchMetrics} /> : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          <div className="glass-panel">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
              <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <FiTrendingUp /> {currentTabMeta.label} Time Series ({currentRangeMeta.label})
              </h3>
              <code style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{currentTabMeta.promql}</code>
            </div>
            {chartData.length > 0 ? (
              <ResponsiveContainer width="100%" height={240}>
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                  <XAxis dataKey="time" tick={{ fontSize: 11, fill: 'var(--text-secondary)' }} />
                  <YAxis tick={{ fontSize: 11, fill: 'var(--text-secondary)' }} unit={` ${currentTabMeta.unit}`} />
                  <Tooltip
                    contentStyle={{ background: 'var(--bg-panel)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8 }}
                  />
                  <Line type="monotone" dataKey="value" stroke="#22d3ee" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <EmptyState message="No time-series points returned for this range" />
            )}
          </div>

          <div className="glass-panel">
            <h3 style={{ marginBottom: '1rem', textTransform: 'capitalize' }}>{activeTab} Instant Queries</h3>
            {metrics && Object.keys(metrics).length > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {Object.entries(metrics).map(([key, value]) => (
                  <div key={key} style={{ padding: '0.75rem', background: 'rgba(255,255,255,0.03)', borderRadius: '4px' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                      <code style={{ color: 'var(--accent-color)', fontSize: '0.85rem' }}>{key}</code>
                      <span className={`badge ${value?.status === 'success' ? 'success' : 'danger'}`}>{value?.status || 'unknown'}</span>
                    </div>
                    {value?.data?.result?.length > 0 ? (
                      <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                        {value.data.result.map((r, i) => (
                          <div key={i} style={{ padding: '0.25rem 0', borderBottom: i < value.data.result.length - 1 ? '1px solid rgba(255,255,255,0.05)' : 'none' }}>
                            <span style={{ color: 'var(--text-primary)' }}>{r.value?.[1] || 'N/A'}</span>
                            {r.metric && Object.keys(r.metric).length > 0 && (
                              <span style={{ marginLeft: '0.5rem', opacity: 0.7 }}>
                                {Object.entries(r.metric).map(([k, v]) => `${k}="${v}"`).join(', ')}
                              </span>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : (
                      <EmptyState message={value?.error || 'No data returned'} />
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState message="No metrics data returned. If this persists after configuration, verify Prometheus URL and credentials." />
            )}
          </div>
        </div>
      )}
    </div>
  );
}


