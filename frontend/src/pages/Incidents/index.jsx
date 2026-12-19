import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { FiEye, FiCheckCircle, FiRefreshCw, FiAlertTriangle, FiActivity, FiClock, FiTrendingUp, FiBarChart2, FiLayers } from 'react-icons/fi';
import * as orchestrationService from '../../services/orchestrationService';
import { formatDate } from '../../utils/helpers';
import { useToast } from '../../components/Notifications/toastContext';
import { DataTable } from '../../components/Tables/DataTable';
import { ConfirmDialog } from '../../components/Common/ConfirmDialog';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { EmptyState } from '../../components/Common/EmptyState';
import { StatCard } from '../../components/Cards/StatCard';
import { usePolling } from '../../hooks/usePolling';

export default function Incidents() {
  const navigate = useNavigate();
  const toast = useToast();
  const [incidents, setIncidents] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [statusFilter, setStatusFilter] = useState('all');
  const [severityFilter, setSeverityFilter] = useState('all');
  const [confirmResolveId, setConfirmResolveId] = useState(null);
  const [resolving, setResolving] = useState(false);
  const [lastFetched, setLastFetched] = useState(null);

  const fetchIncidents = useCallback(async () => {
    try {
      const params = {};
      if (statusFilter !== 'all') params.status = statusFilter;
      if (severityFilter !== 'all') params.severity = severityFilter;
      const [incidentsData, statsData] = await Promise.all([
        orchestrationService.getIncidents(params),
        orchestrationService.getOrchestrationDashboard(),
      ]);
      setIncidents(Array.isArray(incidentsData) ? incidentsData : []);
      setStats(statsData);
      setLastFetched(new Date());
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [statusFilter, severityFilter]);

  // Auto-refresh every 10 seconds using usePolling
  usePolling(fetchIncidents, 10000, true);

  // Also fetch on mount and when filters change
  useEffect(() => { (async () => { await fetchIncidents(); })(); }, [fetchIncidents]);

  const handleConfirmResolve = async () => {
    if (!confirmResolveId) return;
    setResolving(true);
    try {
      await orchestrationService.resolveIncident(confirmResolveId);
      toast.success(`Incident ${confirmResolveId} resolved`);
      setConfirmResolveId(null);
      await fetchIncidents();
    } catch (err) {
      toast.error(err?.response?.data?.msg || 'Failed to resolve incident');
    } finally {
      setResolving(false);
    }
  };

  const severityCounts = { critical: 0, high: 0, medium: 0, low: 0 };
  const categoryCounts = {};
  incidents.forEach(inc => {
    severityCounts[inc.severity] = (severityCounts[inc.severity] || 0) + 1;
    if (inc.category) categoryCounts[inc.category] = (categoryCounts[inc.category] || 0) + 1;
  });
  const sortedCategories = Object.entries(categoryCounts).sort((a, b) => b[1] - a[1]).slice(0, 5);
  const latestIncident = incidents.length > 0 ? incidents[0] : null;

  const [updatedLabel, setUpdatedLabel] = useState('');

  useEffect(() => {
    const updateLabel = () => {
      if (!lastFetched) {
        setUpdatedLabel('');
        return;
      }
      const secondsAgo = Math.floor((Date.now() - lastFetched.getTime()) / 1000);
      if (secondsAgo < 60) {
        setUpdatedLabel(`updated ${secondsAgo}s ago`);
      } else {
        const minutesAgo = Math.floor(secondsAgo / 60);
        setUpdatedLabel(`updated ${minutesAgo}m ago`);
      }
    };
    updateLabel();
    const interval = setInterval(updateLabel, 1000);
    return () => clearInterval(interval);
  }, [lastFetched]);

  const columns = [
    { key: 'incident_id', label: 'ID', style: { color: 'var(--text-secondary)', fontFamily: 'monospace' }, render: (row) => row.incident_id },
    { key: 'summary', label: 'Summary', render: (row) => <strong>{row.summary}</strong> },
    { key: 'severity', label: 'Severity', render: (row) => <span className={`badge ${row.severity === 'critical' ? 'danger' : row.severity === 'high' ? 'warning' : 'neutral'}`}>{row.severity}</span> },
    { key: 'category', label: 'Category', render: (row) => <span className="badge neutral">{row.category || 'N/A'}</span> },
    { key: 'repository', label: 'Repository', style: { color: 'var(--text-secondary)' }, render: (row) => row.repository || '—' },
    { key: 'status', label: 'Status', render: (row) => <span className={`badge ${row.status === 'resolved' ? 'success' : row.status === 'open' ? 'warning' : 'neutral'}`}>{row.status}</span> },
    { key: 'created_at', label: 'Created', style: { color: 'var(--text-secondary)' }, render: (row) => row.created_at ? formatDate(row.created_at) : '—' },
    {
      key: 'actions', label: 'Actions',
      render: (row) => (
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <button className="btn" style={{ padding: '0.4rem 0.8rem', fontSize: '0.8rem' }} onClick={() => navigate(`/incidents/${row.incident_id}`)}>
            <FiEye size={14} /> View
          </button>
          {row.status !== 'resolved' && (
            <button className="btn btn-success" style={{ padding: '0.4rem 0.8rem', fontSize: '0.8rem' }} onClick={() => setConfirmResolveId(row.incident_id)}>
              <FiCheckCircle size={14} /> Resolve
            </button>
          )}
        </div>
      ),
    },
  ];

  if (loading) return <LoadingSpinner />;
  if (error) return <NetworkError error={error} onRetry={fetchIncidents} />;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Incidents</h1>
          <p className="page-subtitle">Incidents generated by the orchestration engine from correlated DevOps events.</p>
        </div>
        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.25rem' }}>
          {updatedLabel}
        </div>
      </div>

      <div className="grid-cards" style={{ marginBottom: '2rem' }}>
        <StatCard icon={FiAlertTriangle} label="Active Incidents" value={stats?.active_incidents ?? incidents.filter(i => i.status === 'open').length} color="red" />
        <StatCard icon={FiActivity} label="Critical Incidents" value={stats?.critical_incidents ?? incidents.filter(i => i.severity === 'critical').length} color="red" />
        <StatCard icon={FiClock} label="Avg Resolution Time" value={stats?.avg_resolution_time_seconds ? `${Math.round(stats.avg_resolution_time_seconds)}s` : 'N/A'} color="blue" />
      </div>

      <div className="grid-cards" style={{ marginBottom: '2rem' }}>
        <div className="glass-panel">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
            <FiBarChart2 size={20} style={{ color: 'var(--accent-color)' }} />
            <h3 style={{ margin: 0 }}>Severity Distribution</h3>
          </div>
          {Object.keys(severityCounts).some(k => severityCounts[k] > 0) ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              {Object.entries(severityCounts).map(([sev, count]) => (
                <div key={sev} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                  <span className={`badge ${sev === 'critical' ? 'danger' : sev === 'high' ? 'warning' : sev === 'medium' ? 'neutral' : 'success'}`}
                    style={{ minWidth: '5rem', textAlign: 'center' }}>{sev}</span>
                  <div style={{ flex: 1, height: '0.5rem', background: 'rgba(255,255,255,0.05)', borderRadius: '4px', overflow: 'hidden' }}>
                    <div style={{
                      width: `${incidents.length > 0 ? (count / incidents.length) * 100 : 0}%`,
                      height: '100%',
                      background: sev === 'critical' ? 'var(--danger-color)' : sev === 'high' ? 'var(--warning-color)' : sev === 'medium' ? 'var(--accent-color)' : 'var(--success-color)',
                      borderRadius: '4px',
                      transition: 'width 0.3s',
                    }} />
                  </div>
                  <span style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', minWidth: '2rem', textAlign: 'right' }}>{count}</span>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState message="No active incidents" />
          )}
        </div>
        <div className="glass-panel">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
            <FiLayers size={20} style={{ color: 'var(--accent-color)' }} />
            <h3 style={{ margin: 0 }}>Top Failure Categories</h3>
          </div>
          {sortedCategories.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              {sortedCategories.map(([cat, count]) => (
                <div key={cat} style={{ display: 'flex', justifyContent: 'space-between', padding: '0.4rem 0.6rem', background: 'rgba(255,255,255,0.03)', borderRadius: '4px' }}>
                  <span className="badge neutral">{cat}</span>
                  <span style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>{count} incident{count !== 1 ? 's' : ''}</span>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState message="No data available" />
          )}
        </div>
      </div>

      <div className="grid-cards" style={{ marginBottom: '2rem' }}>
        <div className="glass-panel" style={{ cursor: 'pointer' }} onClick={() => navigate('/incidents')}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
            <FiTrendingUp size={20} style={{ color: 'var(--accent-color)' }} />
            <h3 style={{ margin: 0 }}>Latest Incident</h3>
          </div>
          {latestIncident ? (
            <div onClick={() => navigate(`/incidents/${latestIncident.incident_id}`)} style={{ cursor: 'pointer' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
                <span className={`badge ${latestIncident.severity === 'critical' ? 'danger' : latestIncident.severity === 'high' ? 'warning' : 'neutral'}`}>
                  {latestIncident.severity}
                </span>
                <span className={`badge ${latestIncident.status === 'open' ? 'warning' : 'success'}`}>{latestIncident.status}</span>
              </div>
              <p style={{ fontWeight: 600, marginBottom: '0.25rem' }}>{latestIncident.summary}</p>
              {latestIncident.repository && <p style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>{latestIncident.repository}{latestIncident.build_number ? ` · build #${latestIncident.build_number}` : ''}</p>}
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.75rem' }}>
                {latestIncident.created_at ? formatDate(latestIncident.created_at) : ''}
              </p>
            </div>
          ) : (
            <EmptyState message="No incidents yet" />
          )}
        </div>
        <div className="glass-panel">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
            <FiLayers size={20} style={{ color: 'var(--accent-color)' }} />
            <h3 style={{ margin: 0 }}>Registered Collectors</h3>
          </div>
          {stats?.registered_collectors?.length > 0 ? (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
              {stats.registered_collectors.map(c => (
                <span key={c} className="badge neutral">{c}</span>
              ))}
            </div>
          ) : (
            <EmptyState message="No collectors registered" />
          )}
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.75rem', marginTop: '0.75rem' }}>
            {stats?.event_buffer_size ?? 0} events in buffer
          </p>
        </div>
      </div>

      <div className="glass-panel">
        <div style={{ display: 'flex', gap: '0.6rem', alignItems: 'center', flexWrap: 'wrap', marginBottom: '1rem' }}>
          <select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            style={{ fontSize: '0.82rem', padding: '0.4rem 0.7rem' }}
          >
            <option value="all">All Statuses</option>
            <option value="open">Open</option>
            <option value="investigating">Investigating</option>
            <option value="resolved">Resolved</option>
          </select>
          <select
            aria-label="Filter by severity"
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            style={{ fontSize: '0.82rem', padding: '0.4rem 0.7rem' }}
          >
            <option value="all">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          <button className="btn btn-secondary btn-sm" onClick={fetchIncidents}>
            <FiRefreshCw size={14} /> Refresh
          </button>
        </div>

        <DataTable
          columns={columns}
          data={incidents}
          searchPlaceholder="Search incidents..."
          emptyMessage="No incidents match the selected filters."
        />
      </div>

      <ConfirmDialog
        open={Boolean(confirmResolveId)}
        title="Resolve Incident"
        message={`Mark incident ${confirmResolveId} as resolved?`}
        confirmLabel="Resolve"
        variant="primary"
        loading={resolving}
        onConfirm={handleConfirmResolve}
        onCancel={() => setConfirmResolveId(null)}
      />
    </div>
  );
}