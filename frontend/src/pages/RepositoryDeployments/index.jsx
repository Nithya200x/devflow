import { useState, useEffect, useCallback, Fragment } from 'react';
import { useParams, Link } from 'react-router-dom';
import {
  FiLayers, FiCheckCircle, FiXCircle, FiClock, FiLoader, FiArrowUp,
  FiRefreshCw, FiTerminal, FiChevronDown, FiChevronUp, FiExternalLink
} from 'react-icons/fi';
import * as githubService from '../../services/githubService';
import * as deploymentService from '../../services/deploymentService';
import { Breadcrumbs } from '../../components/Repository/Breadcrumbs';
import { RepositoryTabs } from '../../components/Repository/RepositoryTabs';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { EmptyState } from '../../components/Common/EmptyState';

const shortSha = (sha) => (sha ? String(sha).slice(0, 7) : '-');

const statusIcon = (status) => {
  switch (status) {
    case 'success': return <FiCheckCircle size={14} />;
    case 'failed': return <FiXCircle size={14} />;
    case 'rolled_back': return <FiArrowUp size={14} />;
    case 'queued':
    case 'building':
    case 'deploying': return <FiLoader size={14} className="spin" />;
    default: return <FiClock size={14} />;
  }
};

const statusBadge = (status) => {
  const map = {
    success: 'success',
    failed: 'danger',
    rolled_back: 'warning',
    queued: 'neutral',
    building: 'warning',
    deploying: 'warning',
  };
  if (!status) return <span className="badge neutral">unknown</span>;
  return (
    <span className={`badge ${map[status] || 'neutral'}`}>
      {statusIcon(status)}
      {status.replace('_', ' ')}
    </span>
  );
};

export default function RepositoryDeployments() {
  const { repoId } = useParams();
  const [repo, setRepo] = useState(null);
  const [deployments, setDeployments] = useState([]);
  const [projectId, setProjectId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [expandedId, setExpandedId] = useState(null);
  const [logs, setLogs] = useState({});
  const [logsLoading, setLogsLoading] = useState(null);

  const fetchData = useCallback(async () => {
    try {
      setLoading(true);
      const repoData = await githubService.getRepoDetails(repoId);
      setRepo(repoData);

      const connected = await githubService.getConnectedRepos().catch(() => []);
      const match = (Array.isArray(connected) ? connected : [])
        .find((r) => String(r.id) === String(repoId));
      const pid = match?.project_id ?? null;
      setProjectId(pid);

      if (pid) {
        const deps = await deploymentService.getDeployments({ project_id: pid });
        setDeployments(Array.isArray(deps) ? deps : []);
      } else {
        setDeployments([]);
      }
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [repoId]);

  const toggleLogs = useCallback(async (deployment) => {
    const key = deployment.id;
    if (expandedId === key) {
      setExpandedId(null);
      return;
    }
    setExpandedId(key);
    if (logs[key]) return;
    try {
      setLogsLoading(key);
      const data = await deploymentService.getDeploymentLogs(key);
      const entries = Array.isArray(data?.logs) ? data.logs : [];
      setLogs((cur) => ({ ...cur, [key]: entries }));
    } catch (err) {
      setLogs((cur) => ({
        ...cur,
        [key]: [{ stage: 'error', message: err?.response?.data?.msg || 'Failed to load logs' }],
      }));
    } finally {
      setLogsLoading(null);
    }
  }, [expandedId, logs]);

  useEffect(() => { fetchData(); }, [fetchData]);

  if (loading) return <LoadingSpinner />;
  if (error) return <NetworkError error={error} onRetry={fetchData} />;
  if (!repo) return null;

  return (
    <div>
      <Breadcrumbs items={[
        { label: 'Dashboard', path: '/' },
        { label: 'GitHub', path: '/github' },
        { label: 'Repositories', path: '/github/repos' },
        { label: repo.name, path: `/github/repos/${repoId}` },
        { label: 'Deployments' },
      ]} />

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '1rem' }}>
        <h1 className="page-title" style={{ margin: 0 }}>{repo.name} — Deployments</h1>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          {projectId && (
            <Link className="btn btn-secondary" to={`/repositories/${projectId}`}>
              <FiExternalLink size={14} /> Command Center
            </Link>
          )}
          <button className="btn" onClick={fetchData}>
            <FiRefreshCw size={16} /> Refresh
          </button>
        </div>
      </div>

      <RepositoryTabs repoId={repoId} />

      {!projectId ? (
        <div style={{ marginTop: '2rem' }}>
          <EmptyState
            icon={FiLayers}
            message="Not connected as a DevFlow project"
            description="This repository has no deployment history because it is not connected as a DevFlow project. Connect it from the Repositories page to enable deployments."
          />
        </div>
      ) : deployments.length === 0 ? (
        <div style={{ marginTop: '2rem' }}>
          <EmptyState
            icon={FiLayers}
            message="No Deployments"
            description="No deployment history available for this project yet. Trigger one from the Deployments page."
          />
        </div>
      ) : (
        <div className="glass-panel" style={{ padding: '1.25rem', marginTop: '1.5rem' }}>
          <h3 style={{ fontSize: '0.9rem', marginBottom: '1rem' }}>
            Deployment History ({deployments.length})
          </h3>
          <table style={{ width: '100%', fontSize: '0.85rem' }}>
            <thead>
              <tr>
                <th style={{ textAlign: 'left', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}>ID</th>
                <th style={{ textAlign: 'left', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}>Commit</th>
                <th style={{ textAlign: 'left', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}>Branch</th>
                <th style={{ textAlign: 'left', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}>Env</th>
                <th style={{ textAlign: 'left', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}>Status</th>
                <th style={{ textAlign: 'left', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}>Started</th>
                <th style={{ textAlign: 'left', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}>Triggered By</th>
                <th style={{ textAlign: 'right', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}>Logs</th>
              </tr>
            </thead>
            <tbody>
              {deployments.map((d) => (
                <Fragment key={d.id}>
                  <tr style={{ borderTop: '1px solid rgba(255,255,255,0.06)' }}>
                    <td style={{ padding: '0.5rem 0', fontFamily: 'monospace' }}>{d.deployment_id || `#${d.id}`}</td>
                    <td style={{ fontFamily: 'monospace' }}>{shortSha(d.commit_sha)}</td>
                    <td>{d.branch || '-'}</td>
                    <td>{d.environment || '-'}</td>
                    <td>{statusBadge(d.status)}</td>
                    <td style={{ color: 'var(--text-secondary)' }}>{d.started_at || d.created_at || '-'}</td>
                    <td style={{ color: 'var(--text-secondary)' }}>{d.triggered_by || '-'}</td>
                    <td style={{ textAlign: 'right' }}>
                      <button
                        className="btn btn-secondary"
                        style={{ fontSize: '0.75rem', padding: '0.25rem 0.5rem', display: 'inline-flex', alignItems: 'center', gap: '0.25rem' }}
                        onClick={() => toggleLogs(d)}
                        aria-label="Toggle logs"
                      >
                        <FiTerminal size={12} />
                        {expandedId === d.id ? <FiChevronUp size={12} /> : <FiChevronDown size={12} />}
                      </button>
                    </td>
                  </tr>
                  {expandedId === d.id && (
                    <tr>
                      <td colSpan={8} style={{ padding: '0.5rem 0 1rem' }}>
                        <div style={{ background: '#1a1a2e', maxHeight: 260, overflow: 'auto', padding: '0.75rem', borderRadius: 8 }}>
                          {logsLoading === d.id ? (
                            <div style={{ color: 'var(--text-secondary)', fontFamily: 'monospace', fontSize: '0.78rem' }}>
                              Loading logs…
                            </div>
                          ) : (logs[d.id] || []).length === 0 ? (
                            <div style={{ color: 'var(--text-secondary)', fontFamily: 'monospace', fontSize: '0.78rem' }}>
                              No logs recorded for this deployment.
                            </div>
                          ) : (
                            (logs[d.id] || []).map((line, i) => (
                              <div
                                key={i}
                                style={{
                                  color: /error|fail/i.test(line.stage || '') ? '#ef4444' : '#e5e7eb',
                                  fontFamily: 'monospace', fontSize: '0.78rem', lineHeight: 1.6,
                                }}
                              >
                                {line.stage ? `[${line.stage}] ` : ''}{line.message}
                              </div>
                            ))
                          )}
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
