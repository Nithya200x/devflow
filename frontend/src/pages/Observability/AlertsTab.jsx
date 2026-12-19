import { useState, useEffect, useCallback, useMemo } from 'react';
import { FiRefreshCw, FiExternalLink, FiBarChart2, FiSlash, FiXCircle, FiCheckCircle, FiFileText, FiAlertTriangle } from 'react-icons/fi';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { EmptyState } from '../../components/Common/EmptyState';
import { ConfirmDialog } from '../../components/Common/ConfirmDialog';
import { DataTable } from '../../components/Tables/DataTable';
import { useToast } from '../../components/Notifications/toastContext';
import * as alertmanagerService from '../../services/alertmanagerService';
import { formatDate } from '../../utils/helpers';

const SEVERITY_COLORS = {
  critical: '#ef4444',
  warning: '#f59e0b',
  info: '#3b82f6',
  none: '#6b7280',
};

function formatTime(ts) {
  if (!ts) return '—';
  const d = new Date(ts);
  if (isNaN(d.getTime())) return ts;
  return formatDate(ts);
}

function SilenceForm({ onCreated }) {
  const toast = useToast();
  const [alertname, setAlertname] = useState('');
  const [severity, setSeverity] = useState('');
  const [duration, setDuration] = useState('1h');
  const [comment, setComment] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const matchers = [];
      if (alertname) matchers.push({ name: 'alertname', value: alertname, isRegex: false });
      if (severity) matchers.push({ name: 'severity', value: severity, isRegex: false });
      if (matchers.length === 0) {
        setError('Add at least one matcher (alert name or severity)');
        setSubmitting(false);
        return;
      }
      await alertmanagerService.createSilence({ matchers, duration, comment });
      toast.success('Silence created');
      setAlertname('');
      setSeverity('');
      setDuration('1h');
      setComment('');
      if (onCreated) onCreated();
    } catch (err) {
      const msg = err?.response?.data?.msg || err.message || 'Failed to create silence';
      setError(msg);
      toast.error(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
        <div className="input-group" style={{ margin: 0 }}>
          <label>Alert Name</label>
          <input type="text" placeholder="e.g. DevFlowHighCPU" value={alertname} onChange={e => setAlertname(e.target.value)} />
        </div>
        <div className="input-group" style={{ margin: 0 }}>
          <label>Severity</label>
          <select value={severity} onChange={e => setSeverity(e.target.value)}>
            <option value="">Any</option>
            <option value="critical">Critical</option>
            <option value="warning">Warning</option>
            <option value="info">Info</option>
          </select>
        </div>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
        <div className="input-group" style={{ margin: 0 }}>
          <label>Duration</label>
          <select value={duration} onChange={e => setDuration(e.target.value)}>
            <option value="15m">15 minutes</option>
            <option value="30m">30 minutes</option>
            <option value="1h">1 hour</option>
            <option value="2h">2 hours</option>
            <option value="6h">6 hours</option>
            <option value="24h">24 hours</option>
            <option value="7d">7 days</option>
          </select>
        </div>
        <div className="input-group" style={{ margin: 0 }}>
          <label>Comment</label>
          <input type="text" placeholder="Why silence?" value={comment} onChange={e => setComment(e.target.value)} />
        </div>
      </div>
      {error && <p style={{ color: '#ef4444', fontSize: '0.82rem' }}>{error}</p>}
      <button className="btn btn-primary btn-sm" type="submit" disabled={submitting} style={{ alignSelf: 'flex-end' }}>
        <FiSlash size={14} /> {submitting ? 'Creating...' : 'Create Silence'}
      </button>
    </form>
  );
}

function AlertmanagerNotConfigured() {
  return (
    <div className="glass-panel" style={{ textAlign: 'center', padding: '3rem' }}>
      <FiAlertTriangle size={48} style={{ color: 'var(--text-secondary)', marginBottom: '1rem' }} />
      <h3 style={{ marginBottom: '0.5rem' }}>Alertmanager Not Connected</h3>
      <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem', maxWidth: '500px', marginLeft: 'auto', marginRight: 'auto' }}>
        Alertmanager is not configured. To enable alerts, set <code>ALERTMANAGER_URL</code> in your backend <code>.env</code> file.
      </p>
      <div style={{ textAlign: 'left', maxWidth: '500px', margin: '0 auto 1.5rem', padding: '1rem', background: 'rgba(0,0,0,0.2)', borderRadius: '6px', fontSize: '0.8rem' }}>
        <strong>Quick setup:</strong>
        <ol style={{ margin: '0.5rem 0 0 1.2rem', lineHeight: '1.8', color: 'var(--text-secondary)' }}>
          <li>Add <code>ALERTMANAGER_URL=http://alertmanager:9093</code> to backend <code>.env</code></li>
          <li>Optionally add <code>ALERTMANAGER_WEBHOOK_SECRET</code> for webhook verification</li>
          <li>Restart the backend</li>
        </ol>
      </div>
      <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'center', flexWrap: 'wrap' }}>
        <a href="/docs/OBSERVABILITY.md" target="_blank" rel="noopener noreferrer" className="btn btn-primary btn-sm">
          <FiFileText size={14} /> View Observability Docs
        </a>
        <a href="https://prometheus.io/docs/alerting/latest/alertmanager/" target="_blank" rel="noopener noreferrer" className="btn btn-ghost btn-sm">
          <FiExternalLink size={14} /> Alertmanager Docs
        </a>
      </div>
    </div>
  );
}

export function AlertsTab({ amHealth }) {
  const [alerts, setAlerts] = useState([]);
  const [silences, setSilences] = useState([]);
  const [history, setHistory] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [filter, setFilter] = useState('all');
  const [tab, setTab] = useState('active');
  const [showSilenceForm, setShowSilenceForm] = useState(false);
  const [confirmExpireId, setConfirmExpireId] = useState(null);
  const [expiring, setExpiring] = useState(false);
  const toast = useToast();

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const [alertsData, silencesData, historyData, statsData] = await Promise.allSettled([
        alertmanagerService.getAlerts(),
        alertmanagerService.getSilences(),
        alertmanagerService.getAlertHistory({ limit: 50 }),
        alertmanagerService.getAlertStats(),
      ]);
      
      // Check if all critical requests failed
      const allFailed = [alertsData, silencesData, historyData, statsData].every(r => r.status === 'rejected');
      
      if (allFailed) {
        const firstError = [alertsData, silencesData, historyData, statsData].find(r => r.status === 'rejected');
        throw firstError?.reason || new Error('All requests failed');
      }
      
      setAlerts(alertsData.status === 'fulfilled' ? (alertsData.value.alerts || []) : []);
      setSilences(silencesData.status === 'fulfilled' ? (silencesData.value.silences || []) : []);
      setHistory(historyData.status === 'fulfilled' ? (historyData.value.alerts || []) : []);
      setStats(statsData.status === 'fulfilled' ? statsData.value : null);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { (async () => { await fetchData(); })(); }, [fetchData]);

  const handleExpireSilence = async () => {
    if (!confirmExpireId) return;
    setExpiring(true);
    try {
      await alertmanagerService.expireSilence(confirmExpireId);
      toast.success('Silence expired');
      setConfirmExpireId(null);
      await fetchData();
    } catch (err) {
      toast.error(err?.response?.data?.msg || 'Failed to expire silence');
    } finally {
      setExpiring(false);
    }
  };

  const alertColumns = useMemo(() => [
    {
      key: 'alertname',
      label: 'Alert',
      sortValue: (a) => a.alertname || a.labels?.alertname || a.name || '',
      searchValue: (a) => `${a.alertname || a.labels?.alertname || a.name || ''} ${a.summary || a.annotations?.summary || ''}`,
      render: (a) => {
        const name = a.alertname || a.labels?.alertname || a.name || 'Unknown';
        const summary = a.summary || a.annotations?.summary || a.message || '';
        return (
          <div>
            <div style={{ fontWeight: 600 }}>{name}</div>
            {summary && <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)' }}>{summary}</div>}
          </div>
        );
      },
    },
    {
      key: 'status',
      label: 'Status',
      render: (a) => (
        <span className={`badge ${a.status === 'firing' || a.status === 'active' ? 'danger' : 'success'}`}>
          {a.status || 'unknown'}
        </span>
      ),
    },
    {
      key: 'severity',
      label: 'Severity',
      sortValue: (a) => a.severity || a.labels?.severity || 'info',
      render: (a) => {
        const sev = a.severity || a.labels?.severity || 'info';
        return (
          <span className={`badge ${sev === 'critical' ? 'danger' : sev === 'warning' ? 'warning' : 'neutral'}`}>
            {sev}
          </span>
        );
      },
    },
    {
      key: 'namespace',
      label: 'Target',
      sortValue: (a) => a.namespace || a.labels?.namespace || a.pod || '',
      searchValue: (a) => `${a.namespace || a.labels?.namespace || ''} ${a.pod || a.labels?.pod || ''} ${a.instance || ''}`,
      render: (a) => {
        const ns = a.namespace || a.labels?.namespace || '';
        const pod = a.pod || a.labels?.pod || a.instance || '';
        return (
          <span style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>
            {[ns, pod].filter(Boolean).join(' / ') || '—'}
          </span>
        );
      },
    },
    {
      key: 'starts_at',
      label: 'Started',
      sortValue: (a) => a.starts_at || a.startsAt || a.received_at || '',
      style: { color: 'var(--text-secondary)', whiteSpace: 'nowrap', fontSize: '0.8rem' },
      render: (a) => formatTime(a.starts_at || a.startsAt || a.received_at),
    },
    {
      key: 'actions',
      label: 'Links',
      render: (a) => (
        <div style={{ display: 'flex', gap: '0.4rem' }}>
          {a.runbook_url && (
            <a href={a.runbook_url} target="_blank" rel="noopener noreferrer" className="btn btn-ghost btn-sm">
              <FiExternalLink size={12} /> Runbook
            </a>
          )}
          {a.generator_url && (
            <a href={a.generator_url} target="_blank" rel="noopener noreferrer" className="btn btn-ghost btn-sm">
              <FiBarChart2 size={12} /> Prom
            </a>
          )}
        </div>
      ),
    },
  ], []);

  const filteredAlerts = filter === 'all' ? alerts : alerts.filter(a => a.status === filter);
  const firingCount = alerts.filter(a => a.status === 'firing' || a.status === 'active').length;
  const resolvedCount = alerts.filter(a => a.status === 'resolved').length;

  // Show not configured state if Alertmanager is not connected
  if (!amHealth || !['healthy', 'connected', 'configured'].includes(amHealth?.status)) {
    return <AlertmanagerNotConfigured />;
  }

  // Show network error if there was an error fetching data
  if (error) {
    return <NetworkError error={error} onRetry={fetchData} />;
  }

  // Show loading spinner while fetching
  if (loading) {
    return <LoadingSpinner />;
  }

  return (
    <div>
      <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap', marginBottom: '1.5rem' }}>
        <button className="btn btn-ghost btn-sm" onClick={() => setShowSilenceForm(!showSilenceForm)}>
          <FiSlash size={14} /> {showSilenceForm ? 'Hide Silence Form' : 'New Silence'}
        </button>
        <button className="btn" onClick={fetchData} disabled={loading}>
          <FiRefreshCw size={16} className={loading ? 'spin' : ''} /> Refresh
        </button>
      </div>

      {stats && (
        <div className="grid-cards" style={{ marginBottom: '1.5rem' }}>
          <div className="glass-panel" style={{ textAlign: 'center', padding: '1rem' }}>
            <div style={{ fontSize: '1.75rem', fontWeight: 700, color: firingCount > 0 ? '#ef4444' : '#22c55e' }}>{firingCount}</div>
            <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>Active (Firing)</div>
          </div>
          <div className="glass-panel" style={{ textAlign: 'center', padding: '1rem' }}>
            <div style={{ fontSize: '1.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>{stats.total_alerts}</div>
            <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>Total Received</div>
          </div>
          <div className="glass-panel" style={{ textAlign: 'center', padding: '1rem' }}>
            <div style={{ fontSize: '1.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>{silences.length}</div>
            <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>Silences</div>
          </div>
          {stats.by_severity && (
            <div className="glass-panel" style={{ padding: '1rem' }}>
              <div style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.5rem', textTransform: 'uppercase', letterSpacing: '0.05em' }}>By Severity</div>
              <div style={{ display: 'flex', gap: '0.75rem', fontSize: '0.85rem' }}>
                {Object.entries(stats.by_severity).map(([sev, count]) => (
                  <div key={sev} style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                    <span style={{ width: 8, height: 8, borderRadius: '50%', background: SEVERITY_COLORS[sev] || '#6b7280' }} />
                    <span>{sev}: <strong>{count}</strong></span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {showSilenceForm && (
        <div className="glass-panel" style={{ marginBottom: '1.5rem' }}>
          <h3 style={{ fontSize: '0.9rem', marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiSlash size={14} /> Create Silence
          </h3>
          <SilenceForm onCreated={() => { setShowSilenceForm(false); fetchData(); }} />
        </div>
      )}

      <div className="tabs" style={{ marginBottom: '1.5rem' }}>
        {[
          { key: 'active', label: `Active (${alerts.length})` },
          { key: 'history', label: `History (${history.length})` },
          { key: 'silences', label: `Silences (${silences.length})` },
        ].map(t => (
          <button key={t.key} className={`tab ${tab === t.key ? 'active' : ''}`} onClick={() => setTab(t.key)}>
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'active' && (
        <>
          <div className="tabs" style={{ marginBottom: '1rem', borderBottom: 'none', gap: '0.5rem' }}>
            {[
              { key: 'all', label: `All (${alerts.length})` },
              { key: 'firing', label: `Firing (${firingCount})` },
              { key: 'resolved', label: `Resolved (${resolvedCount})` },
            ].map(t => (
              <button key={t.key} className={`btn btn-ghost btn-sm ${filter === t.key ? 'btn-primary' : ''}`} onClick={() => setFilter(t.key)}>
                {t.label}
              </button>
            ))}
          </div>

          {filteredAlerts.length > 0 ? (
            <DataTable
              columns={alertColumns}
              data={filteredAlerts}
              searchPlaceholder="Search active alerts..."
            />
          ) : (
            <EmptyState message={filter !== 'all' ? `No ${filter} alerts` : 'No alerts from Alertmanager. Is it connected?'} />
          )}
        </>
      )}

      {tab === 'history' && (
        <>
          {history.length > 0 ? (
            <DataTable
              columns={alertColumns}
              data={history}
              searchPlaceholder="Search alert history..."
            />
          ) : (
            <EmptyState message="No alert history yet. Alerts received via webhook will appear here." />
          )}
        </>
      )}

      {tab === 'silences' && (
        <>
          {silences.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
              {silences.map((s, i) => {
                const sid = s.id?.split('/')?.pop() || s.id || `silence-${i}`;
                const matchers = s.matchers || [];
                const endsAt = s.ends_at || s.endsAt || '';
                const isExpired = endsAt ? new Date(endsAt) < new Date() : false;
                return (
                  <div key={sid} className="glass-panel" style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.75rem 1rem' }}>
                    <div style={{ color: isExpired ? 'var(--text-muted)' : '#f59e0b', flexShrink: 0 }}>
                      {isExpired ? <FiCheckCircle size={16} /> : <FiSlash size={16} />}
                    </div>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                        {matchers.map((m, mi) => (
                          <span key={mi} className="badge neutral" style={{ fontSize: '0.65rem' }}>{m.name}={m.value}</span>
                        ))}
                        <span className={`badge ${isExpired ? 'neutral' : 'warning'}`} style={{ fontSize: '0.6rem' }}>{isExpired ? 'Expired' : 'Active'}</span>
                      </div>
                      {s.comment && <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>{s.comment}</div>}
                      {endsAt && <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '0.15rem' }}>Expires: {formatTime(endsAt)}</div>}
                    </div>
                    {!isExpired && (
                      <button className="btn btn-ghost btn-sm" style={{ color: '#ef4444' }} onClick={() => setConfirmExpireId(sid)}>
                        <FiXCircle size={12} /> Expire
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          ) : (
            <EmptyState message="No silences configured. Create one to suppress unwanted alerts." />
          )}
        </>
      )}

      <ConfirmDialog
        open={Boolean(confirmExpireId)}
        title="Expire Silence"
        message={`Expire silence ${confirmExpireId}? Matching alerts may resume firing notifications.`}
        confirmLabel="Expire"
        variant="danger"
        loading={expiring}
        onConfirm={handleExpireSilence}
        onCancel={() => setConfirmExpireId(null)}
      />
    </div>
  );
}


