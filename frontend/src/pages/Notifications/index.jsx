import { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  FiBell, FiSend, FiRefreshCw, FiCheckCircle, FiXCircle, FiSlash,
  FiMail, FiGlobe, FiMessageSquare, FiSave, FiActivity,
} from 'react-icons/fi';
import * as orchestrationService from '../../services/orchestrationService';
import * as alertmanagerService from '../../services/alertmanagerService';
import { useToast } from '../../components/Notifications/toastContext';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { EmptyState } from '../../components/Common/EmptyState';
import { formatDate } from '../../utils/helpers';

const PROVIDER_ICONS = {
  slack: FiMessageSquare,
  webhook: FiGlobe,
  smtp: FiMail,
};

const SEVERITIES = ['low', 'medium', 'high', 'critical'];

export default function Notifications() {
  const toast = useToast();
  const [providers, setProviders] = useState([]);
  const [logs, setLogs] = useState([]);
  const [amConfig, setAmConfig] = useState(null);
  const [drafts, setDrafts] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(null);
  const [testing, setTesting] = useState(null);

  const fetchData = useCallback(async () => {
    try {
      const [provData, logsData, amData] = await Promise.all([
        orchestrationService.getNotificationProviders(),
        orchestrationService.getNotificationLogs(50),
        alertmanagerService.getNotificationConfig().catch(() => null),
      ]);
      const list = Array.isArray(provData?.providers) ? provData.providers : [];
      setProviders(list);
      setLogs(Array.isArray(logsData?.logs) ? logsData.logs : []);
      setAmConfig(amData);
      setDrafts((prev) => {
        const next = { ...prev };
        list.forEach((p) => {
          if (!next[p.provider_name]) {
            next[p.provider_name] = {
              webhook_url: '',
              recipient: p.config?.recipient || '',
              min_severity: p.min_severity || 'medium',
            };
          } else {
            next[p.provider_name] = {
              ...next[p.provider_name],
              min_severity: p.min_severity || 'medium',
              recipient: next[p.provider_name].recipient || p.config?.recipient || '',
            };
          }
        });
        return next;
      });
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { (async () => { await fetchData(); })(); }, [fetchData]);

  const handleToggle = async (provider) => {
    try {
      setSaving(provider.provider_name);
      await orchestrationService.updateNotificationProvider(provider.provider_name, {
        enabled: !provider.enabled,
      });
      toast.success(`${provider.label} ${!provider.enabled ? 'enabled' : 'disabled'}`);
      await fetchData();
    } catch (err) {
      toast.error(err?.response?.data?.msg || 'Failed to update provider');
    } finally {
      setSaving(null);
    }
  };

  const handleSaveConfig = async (provider) => {
    const draft = drafts[provider.provider_name] || {};
    const config = {};
    if (provider.provider_name === 'smtp') {
      config.recipient = draft.recipient || '';
    } else if (draft.webhook_url) {
      config.webhook_url = draft.webhook_url;
    }

    try {
      setSaving(provider.provider_name);
      await orchestrationService.updateNotificationProvider(provider.provider_name, {
        min_severity: draft.min_severity || provider.min_severity,
        config,
      });
      setDrafts((prev) => ({
        ...prev,
        [provider.provider_name]: { ...prev[provider.provider_name], webhook_url: '' },
      }));
      toast.success(`Saved settings for ${provider.label}`);
      await fetchData();
    } catch (err) {
      toast.error(err?.response?.data?.msg || 'Failed to save settings');
    } finally {
      setSaving(null);
    }
  };

  const handleTest = async (providerName) => {
    try {
      setTesting(providerName);
      const draft = drafts[providerName] || {};
      const res = await orchestrationService.sendTestNotification({
        provider_name: providerName,
        recipient: draft.recipient || '',
      });
      const first = res?.results?.[0];
      if (first?.status === 'sent') {
        toast.success(`Test notification sent via ${providerName}`);
      } else {
        toast.error(first?.error_message || `Test notification failed for ${providerName}`);
      }
      await fetchData();
    } catch (err) {
      toast.error(err?.response?.data?.msg || 'Failed to send test notification');
    } finally {
      setTesting(null);
    }
  };

  const updateDraft = (name, field, value) => {
    setDrafts((prev) => ({
      ...prev,
      [name]: { ...(prev[name] || {}), [field]: value },
    }));
  };

  if (loading) return <LoadingSpinner />;
  if (error) return <NetworkError error={error} onRetry={fetchData} />;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Notifications</h1>
          <p className="page-subtitle">
            Manage orchestration notification providers, severity thresholds, and delivery logs.
          </p>
        </div>
        <button className="btn" onClick={fetchData}>
          <FiRefreshCw size={16} /> Refresh
        </button>
      </div>

      {/* Configured Providers */}
      <div className="grid-cards" style={{ marginBottom: '2rem' }}>
        {providers.map((p) => {
          const Icon = PROVIDER_ICONS[p.provider_name] || FiBell;
          const draft = drafts[p.provider_name] || {};
          const isBusy = saving === p.provider_name || testing === p.provider_name;

          return (
            <div key={p.provider_name} className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                  <Icon size={20} style={{ color: 'var(--accent-color)' }} />
                  <div>
                    <h3 style={{ margin: 0, fontSize: '1rem' }}>{p.label}</h3>
                    <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                      {p.provider_name}
                    </span>
                  </div>
                </div>
                <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                  <span className={`badge ${p.configured ? 'success' : 'neutral'}`}>
                    {p.configured ? 'Configured' : 'Unconfigured'}
                  </span>
                  <button
                    className={`btn btn-sm ${p.enabled ? 'btn-success' : 'btn-secondary'}`}
                    onClick={() => handleToggle(p)}
                    disabled={isBusy}
                  >
                    {p.enabled ? 'Enabled' : 'Disabled'}
                  </button>
                </div>
              </div>

              <div className="input-group" style={{ margin: 0 }}>
                <label style={{ fontSize: '0.78rem' }}>Minimum Severity Threshold</label>
                <select
                  value={draft.min_severity || p.min_severity || 'medium'}
                  onChange={(e) => updateDraft(p.provider_name, 'min_severity', e.target.value)}
                >
                  {SEVERITIES.map((sev) => (
                    <option key={sev} value={sev}>{sev ? sev.charAt(0).toUpperCase() + sev.slice(1) : sev}</option>
                  ))}
                </select>
              </div>

              {p.provider_name === 'smtp' ? (
                <div className="input-group" style={{ margin: 0 }}>
                  <label style={{ fontSize: '0.78rem' }}>Default Recipient Email</label>
                  <input
                    type="email"
                    placeholder="oncall@example.com"
                    value={draft.recipient || ''}
                    onChange={(e) => updateDraft(p.provider_name, 'recipient', e.target.value)}
                  />
                </div>
              ) : (
                <div className="input-group" style={{ margin: 0 }}>
                  <label style={{ fontSize: '0.78rem' }}>
                    Webhook URL {p.config?.webhook_url_preview ? `(Saved: ${p.config.webhook_url_preview})` : ''}
                  </label>
                  <input
                    type="url"
                    placeholder={p.env_configured ? 'Using env var (enter to override)' : 'https://hooks.slack.com/services/...'}
                    value={draft.webhook_url || ''}
                    onChange={(e) => updateDraft(p.provider_name, 'webhook_url', e.target.value)}
                  />
                </div>
              )}

              <div style={{ display: 'flex', gap: '0.5rem', marginTop: 'auto' }}>
                <button
                  className="btn btn-primary btn-sm"
                  onClick={() => handleSaveConfig(p)}
                  disabled={isBusy}
                >
                  <FiSave size={14} /> {saving === p.provider_name ? 'Saving...' : 'Save'}
                </button>
                <button
                  className="btn btn-secondary btn-sm"
                  onClick={() => handleTest(p.provider_name)}
                  disabled={isBusy}
                >
                  <FiSend size={14} /> {testing === p.provider_name ? 'Sending...' : 'Send Test'}
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {/* Alertmanager Notification Config */}
      {amConfig && (
        <div className="glass-panel" style={{ marginBottom: '2rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '1rem' }}>
              <FiActivity size={18} /> Alertmanager Notification Config
            </h3>
            <span className={`badge ${amConfig.configured ? 'success' : 'neutral'}`}>
              {amConfig.configured ? 'Env Configured' : 'Not Configured'}
            </span>
          </div>
          <div className="deploy-info-grid">
            <div className="deploy-info-item">
              <span className="deploy-info-label">Slack Webhook (Env)</span>
              <span className="deploy-info-value">{amConfig.slack_enabled ? 'Configured' : 'Not set'}</span>
            </div>
            <div className="deploy-info-item">
              <span className="deploy-info-label">SMTP (Env)</span>
              <span className="deploy-info-value">
                {amConfig.smtp_enabled ? `${amConfig.smtp_host} (${amConfig.smtp_from})` : 'Not set'}
              </span>
            </div>
            <div className="deploy-info-item">
              <span className="deploy-info-label">Alertmanager Receivers</span>
              <span className="deploy-info-value">
                {amConfig.receivers?.length ? amConfig.receivers.join(', ') : 'Default DevFlow Webhook'}
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Delivery Log */}
      <div className="glass-panel">
        <h3 style={{ marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <FiBell size={18} /> Recent Delivery Log ({logs.length})
        </h3>
        {logs.length === 0 ? (
          <EmptyState
            icon={FiBell}
            message="No notification deliveries yet"
            description="Notifications sent when incidents are created or resolved, or via Send Test, appear here."
          />
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', fontSize: '0.85rem', borderCollapse: 'collapse' }}>
              <thead>
                <tr>
                  <th style={{ textAlign: 'left', color: 'var(--text-secondary)', padding: '0.5rem' }}>Time</th>
                  <th style={{ textAlign: 'left', color: 'var(--text-secondary)', padding: '0.5rem' }}>Provider</th>
                  <th style={{ textAlign: 'left', color: 'var(--text-secondary)', padding: '0.5rem' }}>Event</th>
                  <th style={{ textAlign: 'left', color: 'var(--text-secondary)', padding: '0.5rem' }}>Incident</th>
                  <th style={{ textAlign: 'left', color: 'var(--text-secondary)', padding: '0.5rem' }}>Severity</th>
                  <th style={{ textAlign: 'left', color: 'var(--text-secondary)', padding: '0.5rem' }}>Status</th>
                  <th style={{ textAlign: 'left', color: 'var(--text-secondary)', padding: '0.5rem' }}>Details</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id} style={{ borderTop: '1px solid rgba(255,255,255,0.06)' }}>
                    <td style={{ padding: '0.55rem', color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}>
                      {log.created_at ? formatDate(log.created_at) : '—'}
                    </td>
                    <td style={{ padding: '0.55rem', fontWeight: 600 }}>{log.provider_name}</td>
                    <td style={{ padding: '0.55rem' }}>
                      <span className="badge neutral">{log.event_type}</span>
                    </td>
                    <td style={{ padding: '0.55rem', fontFamily: 'monospace' }}>
                      {log.incident_id && log.incident_id !== 'INC-TEST-001' ? (
                        <Link to={`/orchestration/incidents/${log.incident_id}`} style={{ color: 'var(--accent-cyan)' }}>
                          {log.incident_id}
                        </Link>
                      ) : (
                        log.incident_id || '—'
                      )}
                    </td>
                    <td style={{ padding: '0.55rem' }}>
                      {log.severity ? (
                        <span className={`badge ${log.severity === 'critical' ? 'danger' : log.severity === 'high' ? 'warning' : 'neutral'}`}>
                          {log.severity}
                        </span>
                      ) : '—'}
                    </td>
                    <td style={{ padding: '0.55rem' }}>
                      <span className={`badge ${log.status === 'sent' ? 'success' : log.status === 'failed' ? 'danger' : 'neutral'}`}>
                        {log.status === 'sent' ? <FiCheckCircle size={11} /> : log.status === 'failed' ? <FiXCircle size={11} /> : <FiSlash size={11} />}
                        {' '}{log.status}
                      </span>
                    </td>
                    <td style={{ padding: '0.55rem', color: log.error_message ? '#ef4444' : 'var(--text-secondary)', maxWidth: '320px' }}>
                      {log.error_message || log.payload_summary || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
