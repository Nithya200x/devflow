import { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  FiArrowLeft, FiClock, FiTag, FiServer, FiCheckCircle,
  FiFileText, FiCpu,
  FiCopy, FiBarChart2, FiAlertOctagon, FiShield
} from 'react-icons/fi';
import * as orchestrationService from '../../services/orchestrationService';
import { formatDate } from '../../utils/helpers';
import { useToast } from '../../components/Notifications/toastContext';
import { ConfirmDialog } from '../../components/Common/ConfirmDialog';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { EmptyState } from '../../components/Common/EmptyState';

export default function IncidentDetails() {
  const { incidentId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const [incident, setIncident] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [resolving, setResolving] = useState(false);

  const fetchIncident = useCallback(async () => {
    try {
      const data = await orchestrationService.getIncident(incidentId);
      setIncident(data);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [incidentId]);

  useEffect(() => { (async () => { await fetchIncident(); })(); }, [fetchIncident]);

  if (loading) return <LoadingSpinner />;
  if (error) return <NetworkError error={error} onRetry={fetchIncident} />;
  if (!incident) return <EmptyState message="Incident not found" />;

  const severityClass = incident.severity === 'critical' ? 'danger' : incident.severity === 'high' ? 'warning' : 'neutral';

  const buildNumber = incident.build_number || '';

  return (
    <div>
      <div className="page-header">
        <div>
          <button className="btn" onClick={() => navigate('/orchestration/incidents')} style={{ marginBottom: '0.75rem' }}>
            <FiArrowLeft size={16} /> Back to Incidents
          </button>
          <h1 className="page-title">{incident.incident_id}</h1>
          <p className="page-subtitle">{incident.summary}</p>
        </div>
        <div style={{ display: 'flex', gap: '0.75rem' }}>
          <span className={`badge ${severityClass}`}>{incident.severity}</span>
          <span className={`badge ${incident.status === 'resolved' ? 'success' : incident.status === 'open' ? 'warning' : 'neutral'}`}>{incident.status}</span>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem', marginBottom: '2rem' }}>
        <div className="glass-panel">
          <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}><FiServer /> Context</h3>
          <div className="deploy-info-grid">
            {incident.repository && <div className="deploy-info-item">
              <span className="deploy-info-label">Repository</span>
              <span className="deploy-info-value"><code>{incident.repository}</code></span>
            </div>}
            {incident.environment && <div className="deploy-info-item">
              <span className="deploy-info-label">Environment</span>
              <span className="deploy-info-value">{incident.environment}</span>
            </div>}
            {incident.branch && <div className="deploy-info-item">
              <span className="deploy-info-label">Branch</span>
              <span className="deploy-info-value"><code>{incident.branch}</code></span>
            </div>}
            {incident.commit_sha && <div className="deploy-info-item">
              <span className="deploy-info-label">Commit</span>
              <span className="deploy-info-value"><code>{incident.commit_sha?.slice(0, 8)}</code></span>
            </div>}
            {buildNumber && <div className="deploy-info-item">
              <span className="deploy-info-label">Build</span>
              <span className="deploy-info-value">#{buildNumber}</span>
            </div>}
            {incident.deployment_id && <div className="deploy-info-item">
              <span className="deploy-info-label">Deployment</span>
              <span className="deploy-info-value">{incident.deployment_id}</span>
            </div>}
          </div>
        </div>

        <div className="glass-panel">
          <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}><FiTag /> Details</h3>
          <div className="deploy-info-grid">
            <div className="deploy-info-item">
              <span className="deploy-info-label">Category</span>
              <span className="deploy-info-value">{incident.category || 'Uncategorized'}</span>
            </div>
            <div className="deploy-info-item">
              <span className="deploy-info-label">Assigned To</span>
              <span className="deploy-info-value">{incident.assigned_to || 'Unassigned'}</span>
            </div>
            <div className="deploy-info-item">
              <span className="deploy-info-label">Created</span>
              <span className="deploy-info-value">{incident.created_at ? formatDate(incident.created_at) : 'N/A'}</span>
            </div>
            <div className="deploy-info-item">
              <span className="deploy-info-label">Resolved</span>
              <span className="deploy-info-value">{incident.resolved_at ? formatDate(incident.resolved_at) : '—'}</span>
            </div>
          </div>
        </div>
      </div>

      {incident.description && (
        <div className="glass-panel" style={{ marginBottom: '2rem' }}>
          <h3>Description</h3>
          <pre style={{ color: 'var(--text-secondary)', lineHeight: '1.6', whiteSpace: 'pre-wrap', fontFamily: 'inherit' }}>{incident.description}</pre>
        </div>
      )}

      {incident.ai_analysis && (
        <div className="glass-panel" style={{ marginBottom: '2rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
              <FiCpu size={18} /> AI Root Cause Analysis
            </h3>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <button className="btn btn-ghost" style={{ fontSize: '0.8rem' }} onClick={() => navigate(`/orchestration/root-cause/${incident.incident_id}`)}>
                Open RCA View
              </button>
              <button className="btn btn-ghost" style={{ fontSize: '0.8rem' }} onClick={() => navigate('/orchestration/root-cause')}>
                View All Analyses
              </button>
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', marginBottom: '0.5rem', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '0.9rem', fontWeight: 600, color: 'var(--accent-color)' }}>{incident.root_cause || 'Unknown'}</span>
            {incident.confidence_score > 0 && (
              <span
                className="badge neutral"
                style={{
                  color: incident.confidence_score > 0.7 ? '#22c55e'
                    : incident.confidence_score > 0.4 ? '#f59e0b' : '#ef4444',
                }}
              >
                <FiBarChart2 size={11} style={{ marginRight: '0.25rem' }} />
                {Math.round(incident.confidence_score * 100)}% confidence
              </span>
            )}
            <span className="badge warning">{incident.affected_components?.length || 0} components affected</span>
          </div>
          <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', lineHeight: '1.6', marginBottom: '0.75rem' }}>{incident.ai_analysis}</div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', marginBottom: '0.5rem' }}>
            {incident.estimated_resolution_time && (
              <div>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', marginBottom: '0.15rem' }}>Estimated Resolution Time</div>
                <div style={{ fontSize: '0.82rem' }}>{incident.estimated_resolution_time}</div>
              </div>
            )}
            {incident.risk_assessment && (
              <div>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', marginBottom: '0.15rem' }}>Risk Assessment</div>
                <div style={{ fontSize: '0.82rem' }}>{incident.risk_assessment}</div>
              </div>
            )}
            {incident.affected_components?.length > 0 && (
              <div style={{ gridColumn: '1 / -1' }}>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>Affected Components</div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem' }}>
                  {incident.affected_components.map((c, i) => (
                    <span key={i} className="badge danger" style={{ fontSize: '0.65rem' }}>{c}</span>
                  ))}
                </div>
              </div>
            )}
          </div>

          {incident.suggested_fixes?.length > 0 && (
            <details open>
              <summary style={{ cursor: 'pointer', color: 'var(--accent-color)', fontSize: '0.85rem' }}>
                <FiCheckCircle size={11} style={{ marginRight: '0.3rem', display: 'inline' }} />
                Suggested Fixes ({incident.suggested_fixes.length})
              </summary>
              <div style={{ marginTop: '0.5rem' }}>
                {incident.suggested_fixes.map((fix, i) => (
                  <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.3rem', background: 'rgba(255,255,255,0.03)', padding: '0.3rem 0.5rem', borderRadius: '4px' }}>
                    <span style={{ flex: 1, fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{fix}</span>
                    <button
                      className="btn btn-ghost btn-sm"
                      style={{ padding: '0.2rem', minWidth: 'auto' }}
                      onClick={() => { navigator.clipboard?.writeText(fix); toast.info('Copied fix command'); }}
                      title="Copy command"
                    >
                      <FiCopy size={12} />
                    </button>
                  </div>
                ))}
              </div>
            </details>
          )}

          {incident.possible_causes?.length > 0 && (
            <div style={{ marginTop: '0.5rem' }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>
                <FiAlertOctagon size={11} style={{ marginRight: '0.3rem', display: 'inline' }} />
                Possible Causes
              </div>
              <ul style={{ margin: 0, paddingLeft: '1rem', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                {incident.possible_causes.map((c, i) => (
                  <li key={i} style={{ marginBottom: '0.15rem' }}>{c}</li>
                ))}
              </ul>
            </div>
          )}

          {incident.preventive_actions?.length > 0 && (
            <div style={{ marginTop: '0.5rem' }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>
                <FiShield size={11} style={{ marginRight: '0.3rem', display: 'inline' }} />
                Preventive Actions
              </div>
              <ul style={{ margin: 0, paddingLeft: '1rem', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                {incident.preventive_actions.map((a, i) => (
                  <li key={i} style={{ marginBottom: '0.15rem' }}>{a}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem', marginBottom: '2rem' }}>
        {/* Evidence Panel */}
        <div className="glass-panel">
          <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>
            <FiFileText size={18} /> Evidence ({incident.evidence?.length || 0})
          </h3>
          {incident.evidence && incident.evidence.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {incident.evidence.map((ev, idx) => (
                <div key={idx} style={{ padding: '0.75rem', background: 'rgba(255,255,255,0.03)', borderRadius: '6px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                    <span className="badge neutral">{ev.source}</span>
                    <span style={{ color: 'var(--text-secondary)', fontSize: '0.75rem' }}>
                      {ev.collected_at ? formatDate(ev.collected_at) : ''}
                    </span>
                  </div>
                  <pre style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', margin: 0, maxHeight: '120px', overflow: 'auto' }}>
                    {JSON.stringify(ev.data, null, 2)}
                  </pre>
                </div>
              ))}
            </div>
          ) : (
            <div style={{ cursor: 'pointer' }} onClick={() => navigate(`/orchestration/evidence/${incident.incident_id}`)}>
              <EmptyState message="No evidence collected" />
            </div>
          )}
        </div>

        {/* Timeline Panel */}
        <div className="glass-panel">
          <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>
            <FiClock size={18} /> Timeline ({incident.timeline?.length || 0})
          </h3>
          {incident.timeline && incident.timeline.length > 0 ? (
            <div style={{ position: 'relative', paddingLeft: '1.5rem', borderLeft: '2px solid rgba(255,255,255,0.1)' }}>
              {incident.timeline.map((entry, idx) => (
                <div key={idx} style={{ marginBottom: '1rem', position: 'relative' }}>
                  <div style={{
                    position: 'absolute', left: '-1.65rem', top: '0.25rem',
                    width: '10px', height: '10px', borderRadius: '50%',
                    background: entry.event_type === 'incident_created' ? 'var(--danger-color)'
                      : entry.event_type === 'incident_resolved' ? 'var(--success-color)'
                      : 'var(--accent-gradient)',
                    border: '2px solid var(--bg-color)',
                  }} />
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginBottom: '0.15rem' }}>
                    {entry.timestamp ? formatDate(entry.timestamp) : ''}
                  </div>
                  <div style={{ fontWeight: 600, fontSize: '0.85rem' }}>{entry.description}</div>
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', marginTop: '0.1rem' }}>
                    <span className="badge neutral" style={{ fontSize: '0.6rem' }}>{entry.source}</span>
                    <span style={{ marginLeft: '0.5rem' }}>{entry.event_type}</span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div style={{ cursor: 'pointer' }} onClick={() => navigate(`/orchestration/timeline/${incident.incident_id}`)}>
              <EmptyState message="No timeline entries" />
            </div>
          )}
        </div>
      </div>

      {incident.status !== 'resolved' && (
        <button className="btn btn-success" onClick={() => setConfirmOpen(true)}>
          <FiCheckCircle size={16} /> Resolve Incident
        </button>
      )}

      <ConfirmDialog
        open={confirmOpen}
        title="Resolve Incident"
        message={`Mark incident ${incident.incident_id} as resolved?`}
        confirmLabel="Resolve"
        variant="primary"
        loading={resolving}
        onConfirm={async () => {
          setResolving(true);
          try {
            await orchestrationService.resolveIncident(incident.incident_id);
            toast.success(`Incident ${incident.incident_id} resolved`);
            setConfirmOpen(false);
            await fetchIncident();
          } catch (err) {
            toast.error(err?.response?.data?.msg || 'Failed to resolve incident');
          } finally {
            setResolving(false);
          }
        }}
        onCancel={() => setConfirmOpen(false)}
      />
    </div>
  );
}
