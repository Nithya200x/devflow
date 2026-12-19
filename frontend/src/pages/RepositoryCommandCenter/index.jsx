import { useState, useEffect, useCallback, useRef } from 'react';
import { useParams, useNavigate, useSearchParams, Link } from 'react-router-dom';
import {
  FiGitBranch, FiStar, FiCode, FiExternalLink, FiCpu, FiServer,
  FiBox, FiActivity, FiAlertTriangle, FiCheckCircle, FiX, FiArrowUp,
  FiTerminal, FiBarChart2, FiClock, FiUser,
  FiRefreshCw, FiGithub, FiGlobe, FiPlus, FiInfo
} from 'react-icons/fi';
import * as projectService from '../../services/projectService';
import * as deploymentService from '../../services/deploymentService';
import * as githubService from '../../services/githubService';
import { getMetricsSummary } from '../../services/metricsService';
import * as pipelineService from '../../services/pipelineService';
import { getHealthScore } from '../../services/repositoryHealthService';
import { usePolling } from '../../hooks/usePolling';
import { useToast } from '../../components/Notifications/toastContext';
import { formatDate as formatDateUtil, formatTime as formatTimeUtil } from '../../utils/helpers';
import { NetworkError } from '../../components/Common/NetworkError';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { Breadcrumbs } from '../../components/Repository/Breadcrumbs';
import HealthScore from '../../components/Common/HealthScore';

function timeAgo(iso) {
  if (!iso) return '';
  const diff = Date.now() - new Date(iso).getTime();
  const sec = Math.floor(diff / 1000);
  if (sec < 60) return 'just now';
  const min = Math.floor(sec / 60);
  if (min < 60) return `${min}m ago`;
  const hr = Math.floor(min / 60);
  if (hr < 24) return `${hr}h ago`;
  return `${Math.floor(hr / 24)}d ago`;
}

const STATUS_MAP = {
  connected: 'success',
  ready: 'active',
  not_configured: 'pending',
  unavailable: 'error',
};

function serviceData(o, key) {
  const d = o[key] || {};
  return {
    status: STATUS_MAP[d.service_status] || 'pending',
    configured: d.configured || false,
    lastChecked: d.last_checked || null,
    errorMessage: d.error_message || null,
    raw: d,
  };
}

function DevFlowTimeline({ overview }) {
  const services = [
    { key: 'github', icon: FiGithub, label: 'GitHub Connection', path: '/github' },
    { key: 'docker', icon: FiBox, label: 'Docker Container Scan', path: '/diagnostics' },
    { key: 'kubernetes', icon: FiServer, label: 'Kubernetes Analysis', path: '/clusters' },
    { key: 'prometheus', icon: FiBarChart2, label: 'Prometheus Metrics', path: '/monitoring/metrics' },
    { key: 'grafana', icon: FiActivity, label: 'Grafana Dashboard', path: '/monitoring/dashboards' },
    { key: 'ai', icon: FiCpu, label: 'AI Root Cause Engine', path: '/orchestration/root-cause' },
  ];
  return (
    <div className="devflow-timeline">
      {services.map((svc) => {
        const Icon = svc.icon;
        const isAI = svc.key === 'ai';
        let status, configured, lastChecked, errorMessage;
        if (isAI) {
          const ai = overview.ai_analysis || {};
          status = ai.latest?.root_cause ? 'success' : 'active';
          configured = true;
          lastChecked = ai.latest?.analyzed_at || null;
          errorMessage = null;
        } else {
          const sd = serviceData(overview, svc.key);
          status = sd.status;
          configured = sd.configured;
          lastChecked = sd.lastChecked;
          errorMessage = sd.errorMessage;
        }

        const isNotConfigured = status === 'pending' && !configured;
        const isError = status === 'error';
        const isConnected = status === 'success';
        const isReady = status === 'active';

        let message;
        if (isAI) {
          message = errorMessage || (isConnected ? 'AI analysis complete' : 'Groq AI active');
        } else if (isNotConfigured) {
          message = 'Credentials not configured';
        } else if (isError) {
          message = errorMessage || 'Connection failed';
        } else if (isConnected) {
          if (svc.key === 'prometheus' && overview.prometheus?.has_kubernetes_metrics === false) {
            message = lastChecked ? `Connected - waiting for metrics (${timeAgo(lastChecked)})` : 'Connected - waiting for metrics';
          } else {
            message = lastChecked ? `Last checked: ${timeAgo(lastChecked)}` : 'Connected';
          }
        } else {
          message = 'Waiting...';
        }

        return (
          <div key={svc.key} className={`timeline-collector ${status}`}>
            <div className="collector-line">
              <div className={`collector-dot ${status}`}>
                <Icon size={14} />
              </div>
              <div className="collector-content">
                <div className="collector-header">
                  <span className="collector-status-icon">
                    {isConnected && <FiCheckCircle size={14} style={{ color: 'var(--success-color)' }} />}
                    {isError && <FiX size={14} style={{ color: 'var(--danger-color)' }} />}
                    {isReady && <FiActivity size={14} style={{ color: 'var(--accent-cyan)' }} />}
                    {isNotConfigured && <FiClock size={14} style={{ color: 'var(--text-muted)' }} />}
                  </span>
                  <span className="collector-label">{svc.label}</span>
                  <span className={`collector-badge ${status}`}>
                    {isConnected ? 'Connected' : isError ? 'Error' : isReady ? 'Ready' : 'Not Configured'}
                  </span>
                </div>
                <div className="collector-message">{message}</div>
                {isNotConfigured && (
                  <Link to={svc.path} className="btn btn-sm btn-ghost collector-connect-btn" style={{ marginTop: '0.35rem', display: 'inline-flex', alignItems: 'center', textDecoration: 'none' }}>
                    <FiPlus size={12} style={{ marginRight: '0.25rem' }} /> Connect Service
                  </Link>
                )}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function RepoStatCard({ icon: Icon, label, value, color = 'blue', trend }) {
  return (
    <div className="glass-panel card-hover stat-card" style={{ gap: '1rem' }}>
      <div className={`stat-icon-wrap ${color}`}><Icon size={22} /></div>
      <div className="stat-body">
        <h3>{label}</h3>
        <p>{value}</p>
        {trend !== undefined && (
          <div className={`stat-trend ${trend >= 0 ? 'up' : 'down'}`}>
            <FiArrowUp size={12} style={{ transform: trend >= 0 ? 'none' : 'rotate(180deg)' }} />
            {Math.abs(trend)}%
          </div>
        )}
      </div>
    </div>
  );
}

function OverviewTab({ overview }) {
  const p = overview.project || {};
  const gh = overview.github || {};
  return (
    <div className="page-enter">
      <div className="stat-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
        <RepoStatCard icon={FiStar} label="Stars" value={gh.stars || p.stars || 0} color="amber" />
        <RepoStatCard icon={FiGitBranch} label="Branches" value={gh.branch_count ?? 0} color="blue" />
        <RepoStatCard icon={FiCode} label="Language" value={p.language || gh.language || 'N/A'} color="cyan" />
        <RepoStatCard icon={FiAlertTriangle} label="Open PRs" value={gh.open_prs ?? 0} color="violet" />
      </div>

      {(gh.latest_commit || gh.latest_commit_date) && (
        <div className="glass-panel" style={{ marginBottom: '1.25rem' }}>
          <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem', fontSize: '0.95rem' }}>
            <FiActivity /> Latest Activity
          </h3>
          <div className="activity-feed">
            <div className="activity-row">
              <div className="activity-dot green"><FiCheckCircle size={14} /></div>
              <div className="activity-desc">
                <div className="activity-text">{gh.latest_commit || 'Repository connected'}</div>
                <div className="activity-time">
                  {gh.latest_commit_author && <><FiUser size={11} /> {gh.latest_commit_author} · </>}
                  {gh.latest_commit_date && formatDateUtil(gh.latest_commit_date)}
                  {gh.latest_commit_sha && <> · <code>{gh.latest_commit_sha}</code></>}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {!gh.latest_commit && gh.connected && !gh.error && (
        <div className="glass-panel" style={{ marginBottom: '1.25rem' }}>
          <div className="empty-state" style={{ padding: '1rem' }}>
            <FiGithub size={24} />
            <h3>Repository connected</h3>
            <p>Fetching latest activity...</p>
          </div>
        </div>
      )}

      {gh.error && !gh.latest_commit && (
        <div className="glass-panel" style={{ marginBottom: '1.25rem', borderColor: 'rgba(239, 68, 68, 0.1)' }}>
          <div className="repo-meta-item" style={{ justifyContent: 'center', padding: '0.75rem' }}>
            <FiAlertTriangle size={14} style={{ color: 'var(--warning-color)' }} />
            <span style={{ color: 'var(--text-secondary)' }}>GitHub sync pending — {gh.error}</span>
          </div>
        </div>
      )}

      <div className="grid-2-cols">
        <div className="glass-panel">
          <h3 style={{ fontSize: '0.95rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiGlobe /> DevFlow Timeline
          </h3>
          <DevFlowTimeline overview={overview} />
        </div>

        <div className="glass-panel">
          <h3 style={{ fontSize: '0.95rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiCpu /> Deployment Info
          </h3>
          {overview.docker?.container_name || overview.kubernetes?.namespace ? (
            <div className="deploy-info-grid">
              <div className="deploy-info-item">
                <span className="deploy-info-label">Default Branch</span>
                <span className="deploy-info-value">{p.default_branch || 'N/A'}</span>
              </div>
              <div className="deploy-info-item">
                <span className="deploy-info-label">Visibility</span>
                <span className="deploy-info-value"><span className={`badge ${p.visibility === 'private' ? 'neutral' : 'success'}`}>{p.visibility || 'public'}</span></span>
              </div>
              {overview.docker?.container_name && (
                <div className="deploy-info-item">
                  <span className="deploy-info-label">Docker Container</span>
                  <span className="deploy-info-value">{overview.docker.container_name}</span>
                </div>
              )}
              {overview.kubernetes?.namespace && (
                <div className="deploy-info-item">
                  <span className="deploy-info-label">K8s Namespace</span>
                  <span className="deploy-info-value">{overview.kubernetes.namespace}</span>
                </div>
              )}
              {overview.kubernetes?.deployment && (
                <div className="deploy-info-item">
                  <span className="deploy-info-label">K8s Deployment</span>
                  <span className="deploy-info-value">{overview.kubernetes.deployment}</span>
                </div>
              )}
            </div>
          ) : (
            <div className="empty-state" style={{ padding: '1rem' }}>
              <FiCpu size={24} />
              <h3>No deployment detected yet</h3>
              <p>Connect CI/CD and infrastructure services to view deployment info</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function PipelineTab({ overview }) {
  const github = overview.github || {};
  const p = overview.project || {};
  const [runs, setRuns] = useState(null);
  const [latestRun, setLatestRun] = useState(null);
  const [jobs, setJobs] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const projectId = p.id;
  const isActive = !!(projectId && github.connected);

  useEffect(() => {
    if (!isActive) return undefined;
    let cancelled = false;
    (async () => {
      try {
        const [runsData, latest] = await Promise.all([
          pipelineService.getPipelineRuns(projectId),
          pipelineService.getLatestPipeline(projectId),
        ]);
        if (cancelled) return;
        setRuns(Array.isArray(runsData) ? runsData : runsData.runs || []);
        setLatestRun(latest || null);

        if (latest?.id) {
          const jobsData = await pipelineService.getPipelineJobs(projectId, latest.id);
          if (!cancelled) setJobs(Array.isArray(jobsData) ? jobsData : []);
        }
      } catch (err) {
        if (!cancelled && err.response?.status !== 401) setError(err);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [isActive, projectId]);

  function conclusionBadge(conclusion) {
    if (conclusion === 'success') return 'success';
    if (conclusion === 'failure' || conclusion === 'cancelled') return 'danger';
    if (conclusion === 'neutral' || conclusion === 'skipped') return 'neutral';
    return 'warning';
  }

  function statusBadge(status) {
    if (status === 'completed') return conclusionBadge(latestRun?.conclusion);
    if (status === 'in_progress' || status === 'queued' || status === 'pending') return 'warning';
    return 'neutral';
  }

  function formatDuration(seconds) {
    if (!seconds && seconds !== 0) return '-';
    if (seconds < 60) return `${seconds}s`;
    const m = Math.floor(seconds / 60);
    const s = seconds % 60;
    return s > 0 ? `${m}m ${s}s` : `${m}m`;
  }

  function formatDate(iso) {
    if (!iso) return '-';
    return formatDateUtil(iso);
  }

  return (
    <div className="page-enter">
      <div className="glass-panel" style={{ marginBottom: '1.25rem' }}>
        <h3 style={{ fontSize: '0.95rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <FiGitBranch /> GitHub Connection
        </h3>
        {github.connected && !github.error ? (
          <div className="repo-meta-item">
            <FiCheckCircle size={14} style={{ color: 'var(--success-color)' }} />
            <span>Connected · {p.full_name || `${p.owner || '?'}/${p.name}`}</span>
          </div>
        ) : github.error ? (
          <div className="repo-meta-item">
            <FiAlertTriangle size={14} style={{ color: 'var(--warning-color)' }} />
            <span>GitHub sync: {github.error}</span>
          </div>
        ) : (
          <div className="repo-meta-item">
            <FiClock size={14} style={{ color: 'var(--text-muted)' }} />
            <span>GitHub connection pending</span>
          </div>
        )}
      </div>

      <div className="glass-panel" style={{ marginBottom: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
          <h3 style={{ fontSize: '0.95rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiTerminal /> GitHub Actions
          </h3>
          {github.connected && (
            <button className="btn btn-ghost btn-sm" onClick={() => { setLoading(true); setError(null); setRuns(null); setLatestRun(null); setJobs(null); }} disabled={loading}>
              <FiRefreshCw size={14} />
            </button>
          )}
        </div>

        {!github.connected ? (
          <div className="empty-state" style={{ padding: '1.5rem' }}>
            <FiTerminal size={24} />
            <h3>Connect GitHub to view pipelines</h3>
            <p>Link your GitHub account in the GitHub tab to see Actions workflow runs</p>
          </div>
        ) : isActive && loading ? (
          <LoadingSpinner text="Loading workflow runs..." />
        ) : error ? (
          <div className="repo-meta-item" style={{ justifyContent: 'center', padding: '0.75rem' }}>
            <FiAlertTriangle size={14} style={{ color: 'var(--warning-color)' }} />
            <span style={{ color: 'var(--text-secondary)' }}>Could not load workflow data</span>
          </div>
        ) : !runs || runs.length === 0 ? (
          <div className="empty-state" style={{ padding: '1.5rem' }}>
            <FiTerminal size={24} />
            <h3>No workflow runs found</h3>
            <p>No GitHub Actions workflows have been triggered for this repository</p>
          </div>
        ) : (
          <>
            {latestRun && (
              <div className="glass-panel" style={{ marginBottom: '1rem', padding: '1rem', background: 'rgba(255,255,255,0.02)' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                    <h4 style={{ fontSize: '0.9rem' }}>Latest Workflow</h4>
                    <span className={`badge ${statusBadge(latestRun.status)}`}>
                      {latestRun.conclusion || latestRun.status}
                    </span>
                  </div>
                  {latestRun.html_url && (
                    <a href={latestRun.html_url} target="_blank" rel="noopener noreferrer" className="btn btn-ghost btn-sm" style={{ fontSize: '0.75rem' }}>
                      <FiExternalLink size={12} style={{ marginRight: '0.25rem' }} />
                      View on GitHub
                    </a>
                  )}
                </div>
                <div className="stat-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.75rem', marginBottom: '0.75rem' }}>
                  <div>
                    <div className="deploy-info-label">Workflow</div>
                    <div className="deploy-info-value" style={{ fontSize: '0.85rem' }}>{latestRun.name || latestRun.display_title || '-'}</div>
                  </div>
                  <div>
                    <div className="deploy-info-label">Branch</div>
                    <div className="deploy-info-value" style={{ fontSize: '0.85rem' }}>
                      <FiGitBranch size={12} style={{ marginRight: '0.25rem', display: 'inline' }} />
                      {latestRun.head_branch || '-'}
                    </div>
                  </div>
                  <div>
                    <div className="deploy-info-label">Commit</div>
                    <div className="deploy-info-value" style={{ fontFamily: 'var(--mono-font)', fontSize: '0.8rem' }}>
                      {latestRun.head_sha ? latestRun.head_sha.substring(0, 7) : '-'}
                    </div>
                  </div>
                  <div>
                    <div className="deploy-info-label">Duration</div>
                    <div className="deploy-info-value">{formatDuration(latestRun.duration_seconds)}</div>
                  </div>
                  <div>
                    <div className="deploy-info-label">Triggered by</div>
                    <div className="deploy-info-value" style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                      {latestRun.actor?.avatar_url && (
                        <img src={latestRun.actor.avatar_url} alt="" style={{ width: 18, height: 18, borderRadius: '50%' }} />
                      )}
                      <FiUser size={12} /> {latestRun.actor?.login || latestRun.triggering_actor?.login || '-'}
                    </div>
                  </div>
                  <div>
                    <div className="deploy-info-label">Started</div>
                    <div className="deploy-info-value" style={{ fontSize: '0.8rem' }}>
                      <FiClock size={12} style={{ marginRight: '0.25rem', display: 'inline' }} />
                      {formatDate(latestRun.created_at)}
                    </div>
                  </div>
                </div>

                {jobs && jobs.length > 0 && (
                  <div style={{ marginTop: '0.75rem' }}>
                    <h4 style={{ fontSize: '0.85rem', marginBottom: '0.5rem', color: 'var(--text-secondary)' }}>Jobs</h4>
                    {jobs.map((job) => (
                      <div key={job.id} className="glass-panel" style={{ padding: '0.75rem', marginBottom: '0.5rem', background: 'rgba(0,0,0,0.15)' }}>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                          <span style={{ fontWeight: 600, fontSize: '0.85rem' }}>{job.name}</span>
                          <span className={`badge ${conclusionBadge(job.conclusion)}`}>
                            {job.conclusion || job.status}
                          </span>
                        </div>
                        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                          {(job.steps || []).map((step) => (
                            <div key={step.number} style={{
                              display: 'flex', alignItems: 'center', gap: '0.35rem',
                              padding: '0.25rem 0.5rem', borderRadius: 'var(--radius-sm)',
                              fontSize: '0.75rem', background: 'rgba(255,255,255,0.04)',
                            }}>
                              <span style={{
                                width: 8, height: 8, borderRadius: '50%',
                                background: step.conclusion === 'success' ? 'var(--success-color)' :
                                            step.conclusion === 'failure' || step.conclusion === 'cancelled' ? 'var(--danger-color)' :
                                            step.status === 'in_progress' ? 'var(--warning-color)' :
                                            step.status === 'queued' ? 'var(--text-muted)' : 'var(--text-muted)',
                                display: 'inline-block', flexShrink: 0,
                              }} />
                              <span>{step.name}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            <div>
              <h4 style={{ fontSize: '0.85rem', marginBottom: '0.5rem', color: 'var(--text-secondary)' }}>
                Recent Runs ({runs.length})
              </h4>
              <div className="table-container">
                <table>
                  <thead>
                    <tr><th>Workflow</th><th>Status</th><th>Branch</th><th>Duration</th><th>Triggered by</th><th>Started</th></tr>
                  </thead>
                  <tbody>
                    {runs.slice(0, 20).map((run) => (
                      <tr key={run.id}>
                        <td style={{ fontWeight: 500, fontSize: '0.85rem' }}>{run.name || run.display_title || '-'}</td>
                        <td>
                          <span className={`badge ${conclusionBadge(run.conclusion)}`}>
                            {run.conclusion || run.status}
                          </span>
                        </td>
                        <td style={{ fontSize: '0.82rem' }}>
                          <FiGitBranch size={11} style={{ marginRight: '0.2rem', display: 'inline' }} />
                          {run.head_branch || '-'}
                        </td>
                        <td style={{ fontSize: '0.82rem' }}>{formatDuration(run.duration_seconds)}</td>
                        <td style={{ fontSize: '0.82rem' }}>
                          {run.actor?.login || run.triggering_actor?.login || '-'}
                        </td>
                        <td style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                          {formatDate(run.created_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </div>

      <div className="glass-panel">
        <h3 style={{ fontSize: '0.95rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <FiBox /> Docker
        </h3>
        {overview.docker?.service_status === 'unavailable' ? (
          <div className="empty-state" style={{ padding: '1.5rem' }}>
            <FiBox size={24} />
            <h3>Docker Engine not connected</h3>
            <p>{overview.docker?.error_message || 'Set DOCKER_HOST or install Docker to enable container monitoring'}</p>
          </div>
        ) : !overview.docker?.configured ? (
          <div className="empty-state" style={{ padding: '1.5rem' }}>
            <FiBox size={24} />
            <h3>Docker not configured</h3>
            <p>Configure a Docker container for this project to enable monitoring</p>
          </div>
        ) : overview.docker?.container_name ? (
          <div className="repo-meta-item">
            <FiCheckCircle size={14} style={{ color: 'var(--success-color)' }} />
            <span>Container <strong>{overview.docker.container_name}</strong> {overview.docker.running ? 'running' : 'stopped'}</span>
            {overview.docker.image && <span style={{ color: 'var(--text-muted)', marginLeft: '0.5rem' }}>({overview.docker.image})</span>}
          </div>
        ) : (
          <div className="empty-state" style={{ padding: '1.5rem' }}>
            <FiBox size={24} />
            <h3>No container configured</h3>
            <p>Connect Docker to enable container monitoring</p>
          </div>
        )}
      </div>
    </div>
  );
}

function InfrastructureTab({ overview, onDeploy, deploying }) {
  const k8s = overview.kubernetes || {};
  const pods = k8s.pods || [];
  const docker = overview.docker || {};
  const containers = docker.containers || [];
  const [showK8sGuide, setShowK8sGuide] = useState(false);
  const [showDockerGuide, setShowDockerGuide] = useState(false);

  const isK8sConnected = overview.kubernetes?.connected && overview.kubernetes?.deployment;
  const isDockerConnected = overview.docker?.connected && containers.length > 0;

  return (
    <div className="page-enter">
      {/* Kubernetes Section */}
      <div className="glass-panel" style={{ marginBottom: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
          <h3 style={{ fontSize: '0.95rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiServer /> Kubernetes
          </h3>
          {!isK8sConnected && (
            <button className="btn btn-ghost btn-sm" onClick={() => setShowK8sGuide(!showK8sGuide)}>
              <FiInfo size={12} /> {showK8sGuide ? 'Hide' : 'Show'} Setup Guide
            </button>
          )}
        </div>

        {isK8sConnected && k8s.namespace ? (
          <>
            <div style={{ display: 'flex', gap: '1rem', marginBottom: '1rem', flexWrap: 'wrap' }}>
              <div><span className="deploy-info-label">Namespace</span><div className="deploy-info-value">{k8s.namespace}</div></div>
              <div><span className="deploy-info-label">Deployment</span><div className="deploy-info-value">{k8s.deployment || 'N/A'}</div></div>
              <div><span className="deploy-info-label">Pods</span><div className="deploy-info-value">{pods.length}</div></div>
            </div>
            {pods.length > 0 && (
              <div className="table-container">
                <table>
                  <thead><tr><th>Pod</th><th>Status</th><th>IP</th><th>Node</th></tr></thead>
                  <tbody>
                    {pods.slice(0, 10).map((pod, i) => (
                      <tr key={pod.name || i}>
                        <td style={{ fontWeight: 600, fontFamily: 'var(--mono-font)', fontSize: '0.8rem' }}>{pod.name}</td>
                        <td>
                          <span className={`badge ${pod.status === 'Running' ? 'success' : 'danger'}`}>
                            {pod.status}
                          </span>
                        </td>
                        <td style={{ fontFamily: 'var(--mono-font)', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{pod.ip || '-'}</td>
                        <td style={{ color: 'var(--text-secondary)' }}>{pod.node || '-'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {pods.length === 0 && (
              <div className="repo-meta-item" style={{ justifyContent: 'center', padding: '0.5rem' }}>
                <FiClock size={14} style={{ color: 'var(--text-muted)' }} />
                <span style={{ color: 'var(--text-secondary)' }}>Deployment configured, awaiting pods</span>
              </div>
            )}
          </>
        ) : (
          <div className="empty-state" style={{ padding: '1.5rem' }}>
            <FiServer size={24} />
            <h3>Kubernetes Not Connected</h3>
            <p>Connect Kubernetes to view pods, deployments, and infrastructure metrics</p>
            {showK8sGuide && (
              <details style={{ marginTop: '1rem', textAlign: 'left', fontSize: '0.8rem' }}>
                <summary style={{ cursor: 'pointer', color: 'var(--accent-color)', marginBottom: '0.5rem' }}>
                  Kubernetes Setup Guide
                </summary>
                <ol style={{ lineHeight: '1.8', color: 'var(--text-secondary)' }}>
                  <li>Ensure <code>kubectl</code> is configured with cluster access</li>
                  <li>Deploy the DevFlow Alloy agent to your cluster (see <a href="/docs/INFRASTRUCTURE.md" target="_blank" rel="noopener noreferrer">docs</a>)</li>
                  <li>Configure <code>KUBERNETES_SERVICE_ACCOUNT</code> or <code>KUBECONFIG</code> in backend <code>.env</code></li>
                  <li>Restart backend - Kubernetes will auto-connect</li>
                </ol>
              </details>
            )}
            {!showK8sGuide && !deploying && (
              <button className="btn btn-primary" style={{ marginTop: '0.75rem' }} onClick={onDeploy} disabled={deploying}>
                <FiArrowUp size={14} style={{ marginRight: '0.35rem' }} />
                {deploying ? 'Deploying…' : 'Deploy Repository'}
              </button>
            )}
          </div>
        )}

        {showK8sGuide && isK8sConnected && (
          <details style={{ marginTop: '1rem', textAlign: 'left', fontSize: '0.8rem' }}>
            <summary style={{ cursor: 'pointer', color: 'var(--accent-color)', marginBottom: '0.5rem' }}>
              Kubernetes Setup Guide
            </summary>
            <ol style={{ lineHeight: '1.8', color: 'var(--text-secondary)' }}>
              <li>Ensure <code>kubectl</code> is configured with cluster access</li>
              <li>Deploy the DevFlow Alloy agent to your cluster (see <a href="/docs/INFRASTRUCTURE.md" target="_blank" rel="noopener noreferrer">docs</a>)</li>
              <li>Configure <code>KUBERNETES_SERVICE_ACCOUNT</code> or <code>KUBECONFIG</code> in backend <code>.env</code></li>
              <li>Restart backend - Kubernetes will auto-connect</li>
            </ol>
          </details>
        )}
      </div>

      {/* Docker Section */}
      <div className="glass-panel">
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
          <h3 style={{ fontSize: '0.95rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiBox /> Docker
          </h3>
          {!isDockerConnected && (
            <button className="btn btn-ghost btn-sm" onClick={() => setShowDockerGuide(!showDockerGuide)}>
              <FiInfo size={12} /> {showDockerGuide ? 'Hide' : 'Show'} Setup Guide
            </button>
          )}
        </div>

        {isDockerConnected ? (
          <>
            <div style={{ display: 'flex', gap: '1rem', marginBottom: '1rem', flexWrap: 'wrap' }}>
              <div><span className="deploy-info-label">Host</span><div className="deploy-info-value">{docker.host || 'local'}</div></div>
              <div><span className="deploy-info-label">Containers</span><div className="deploy-info-value">{containers.length}</div></div>
              <div><span className="deploy-info-label">Running</span><div className="deploy-info-value">{containers.filter(c => c.state === 'running').length}</div></div>
            </div>
            {containers.length > 0 && (
              <div className="table-container">
                <table>
                  <thead><tr><th>Container</th><th>Image</th><th>Status</th><th>Ports</th></tr></thead>
                  <tbody>
                    {containers.slice(0, 10).map((c, i) => (
                      <tr key={c.id || i}>
                        <td style={{ fontWeight: 600, fontFamily: 'var(--mono-font)', fontSize: '0.8rem' }}>{(c.names?.[0] || c.id || '').slice(0, 30)}</td>
                        <td style={{ fontFamily: 'var(--mono-font)', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{(c.image || '').slice(0, 40)}</td>
                        <td>
                          <span className={`badge ${c.state === 'running' ? 'success' : c.state === 'exited' ? 'danger' : 'warning'}`}>
                            {c.state}
                          </span>
                        </td>
                        <td style={{ fontFamily: 'var(--mono-font)', fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                          {(c.ports || []).map(p => `${p.private_port}->${p.public_port}`).join(', ') || '-'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {containers.length === 0 && (
              <div className="repo-meta-item" style={{ justifyContent: 'center', padding: '0.5rem' }}>
                <FiClock size={14} style={{ color: 'var(--text-muted)' }} />
                <span style={{ color: 'var(--text-secondary)' }}>Docker connected, no containers running</span>
              </div>
            )}
          </>
        ) : (
          <div className="empty-state" style={{ padding: '1.5rem' }}>
            <FiBox size={24} />
            <h3>Docker Not Connected</h3>
            <p>Connect Docker to view containers, images, and resource usage</p>
            {showDockerGuide && (
              <details style={{ marginTop: '1rem', textAlign: 'left', fontSize: '0.8rem' }}>
                <summary style={{ cursor: 'pointer', color: 'var(--accent-color)', marginBottom: '0.5rem' }}>
                  Docker Setup Guide
                </summary>
                <ol style={{ lineHeight: '1.8', color: 'var(--text-secondary)' }}>
                  <li>Ensure Docker daemon is running and accessible</li>
                  <li>Configure <code>DOCKER_HOST</code> (e.g., <code>unix:///var/run/docker.sock</code> or <code>tcp://host:2376</code>) in backend <code>.env</code></li>
                  <li>For remote Docker, configure TLS certs: <code>DOCKER_CERT_PATH</code></li>
                  <li>Restart backend - Docker will auto-connect</li>
                </ol>
              </details>
            )}
          </div>
        )}

        {showDockerGuide && isDockerConnected && (
          <details style={{ marginTop: '1rem', textAlign: 'left', fontSize: '0.8rem' }}>
            <summary style={{ cursor: 'pointer', color: 'var(--accent-color)', marginBottom: '0.5rem' }}>
              Docker Setup Guide
            </summary>
            <ol style={{ lineHeight: '1.8', color: 'var(--text-secondary)' }}>
              <li>Ensure Docker daemon is running and accessible</li>
              <li>Configure <code>DOCKER_HOST</code> (e.g., <code>unix:///var/run/docker.sock</code> or <code>tcp://host:2376</code>) in backend <code>.env</code></li>
              <li>For remote Docker, configure TLS certs: <code>DOCKER_CERT_PATH</code></li>
              <li>Restart backend - Docker will auto-connect</li>
            </ol>
          </details>
        )}
      </div>
    </div>
  );
}

function MetricsTab({ overview }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchSummary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await getMetricsSummary();
      setData(result);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { (async () => { await fetchSummary(); })(); }, [fetchSummary]);

  const prom = overview.prometheus || {};
  const isConfigured = prom.configured;

  if (!isConfigured) {
    return (
      <div className="glass-panel">
        <div className="empty-state" style={{ padding: '1.5rem' }}>
          <FiBarChart2 size={24} />
          <h3>No metrics available</h3>
          <p>Prometheus not configured</p>
        </div>
      </div>
    );
  }

  if (loading) return <LoadingSpinner text="Loading metrics..." />;
  if (error) return <NetworkError error={error} onRetry={fetchSummary} />;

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

  return (
    <div className="page-enter">
      <div className="glass-panel" style={{ marginBottom: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <h3 style={{ fontSize: '0.95rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiBarChart2 /> Application Metrics
          </h3>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <span className={`badge ${statusClass}`}>{statusLabel}</span>
            <button className="btn btn-ghost btn-sm" onClick={fetchSummary} title="Refresh">
              <FiRefreshCw size={14} />
            </button>
          </div>
        </div>
      </div>

      <div className="stat-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
        <RepoStatCard icon={FiActivity} label="Total Requests" value={requests.toLocaleString()} color="blue" />
        <RepoStatCard icon={FiAlertTriangle} label="Error Rate" value={`${errorRate}%`} color={errorRate > 5 ? 'red' : 'green'} />
        <RepoStatCard icon={FiClock} label="Avg Latency" value={displayLatency} color="violet" />
        <RepoStatCard icon={FiCpu} label="Active Requests" value={activeRequests} color="cyan" />
      </div>

      {status === 'healthy' && (
        <div className="repo-meta-item" style={{ marginTop: '0.75rem' }}>
          <FiCheckCircle size={14} style={{ color: 'var(--success-color)' }} />
          <span>Alloy scraping active · metrics flowing</span>
        </div>
      )}
    </div>
  );
}

function IncidentsTab({ overview }) {
  const incidentData = overview.incidents || {};
  const incidents = incidentData.items || [];
  return (
    <div className="page-enter">
      <div className="glass-panel">
        <h3 style={{ fontSize: '0.95rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <FiAlertTriangle /> Repository Incidents
        </h3>
        {incidents.length === 0 ? (
          <div className="empty-state" style={{ padding: '1.5rem' }}>
            <FiCheckCircle size={24} style={{ color: 'var(--success-color)' }} />
            <h3>No incidents detected</h3>
            <p>Monitoring active · All services operating normally</p>
          </div>
        ) : (
          <div className="table-container">
            <table>
              <thead><tr><th>ID</th><th>Severity</th><th>Summary</th><th>Status</th><th>Root Cause</th></tr></thead>
              <tbody>
                {incidents.slice(0, 20).map((inc, i) => (
                  <tr key={inc.incident_id || i}>
                    <td style={{ fontWeight: 600, fontFamily: 'var(--mono-font)', fontSize: '0.8rem' }}>{inc.incident_id}</td>
                    <td><span className={`badge ${inc.severity === 'critical' || inc.severity === 'high' ? 'danger' : inc.severity === 'medium' ? 'warning' : 'success'}`}>{inc.severity}</span></td>
                    <td style={{ maxWidth: '250px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{inc.summary}</td>
                    <td><span className={`badge ${inc.status === 'open' ? 'warning' : 'success'}`}>{inc.status}</span></td>
                    <td style={{ color: 'var(--text-secondary)', fontSize: '0.82rem' }}>{inc.root_cause || '-'}</td>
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

function AiRcaTab({ overview }) {
  const meta = overview.ai_analysis?.latest || {};

  if (!meta?.root_cause) {
    return (
      <div className="page-enter">
        <div className="glass-panel">
          <div className="empty-state" style={{ padding: '1.5rem' }}>
            <FiCpu size={24} />
            <h3>AI Analysis Ready</h3>
            <p>Groq AI engine active · Incidents will be analyzed automatically</p>
          </div>
        </div>
      </div>
    );
  }

  const confidence = meta.confidence_score || meta.confidence || 0;
  const pct = Math.round(confidence * 100);

  return (
    <div className="page-enter">
      <div className="glass-panel" style={{ marginBottom: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '1.5rem', flexWrap: 'wrap' }}>
          <HealthScore score={pct} label={pct > 70 ? 'High' : pct > 40 ? 'Medium' : 'Low'} color={pct > 70 ? '#10b981' : pct > 40 ? '#f59e0b' : '#ef4444'} size="sm" />
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: '0.25rem' }}>{meta.root_cause}</div>
            <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', marginBottom: '0.5rem' }}>
              {meta.summary || ''}
            </div>
            <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
              <span className="badge connected">Provider: {meta.provider || 'Groq'}</span>
              <span className="badge success">Model: {meta.model || 'llama-3.3-70b-versatile'}</span>
              {meta.severity && <span className={`badge ${meta.severity === 'critical' || meta.severity === 'high' ? 'danger' : meta.severity === 'medium' ? 'warning' : 'success'}`}>{meta.severity}</span>}
            </div>
          </div>
        </div>
      </div>

      <div className="grid-2">
        {meta.affected_components?.length > 0 && (
          <div className="glass-panel">
            <h3 style={{ fontSize: '0.9rem', marginBottom: '0.75rem' }}>Affected Components</h3>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
              {meta.affected_components.map((c, i) => (
                <span key={i} className="badge neutral">{c}</span>
              ))}
            </div>
          </div>
        )}
        {meta.suggested_fixes?.length > 0 && (
          <div className="glass-panel">
            <h3 style={{ fontSize: '0.9rem', marginBottom: '0.75rem' }}>Suggested Fixes</h3>
            <ul style={{ listStyle: 'none', padding: 0 }}>
              {meta.suggested_fixes.map((f, i) => (
                <li key={i} style={{ padding: '0.3rem 0', fontSize: '0.85rem', color: 'var(--text-secondary)', borderBottom: '1px solid rgba(255,255,255,0.04)' }}>
                  {f}
                </li>
              ))}
            </ul>
          </div>
        )}
        {meta.preventive_actions?.length > 0 && (
          <div className="glass-panel">
            <h3 style={{ fontSize: '0.9rem', marginBottom: '0.75rem' }}>Preventive Actions</h3>
            <ul style={{ listStyle: 'none', padding: 0 }}>
              {meta.preventive_actions.map((a, i) => (
                <li key={i} style={{ padding: '0.3rem 0', fontSize: '0.85rem', color: 'var(--text-secondary)', borderBottom: '1px solid rgba(255,255,255,0.04)' }}>
                  {a}
                </li>
              ))}
            </ul>
          </div>
        )}
        {meta.risk_assessment && (
          <div className="glass-panel">
            <h3 style={{ fontSize: '0.9rem', marginBottom: '0.75rem' }}>Risk Assessment</h3>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', lineHeight: 1.6 }}>{meta.risk_assessment}</p>
          </div>
        )}
      </div>

      {meta.estimated_resolution_time && (
        <div className="glass-panel" style={{ marginTop: '1.25rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <FiClock size={20} style={{ color: 'var(--warning-color)' }} />
            <div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Estimated Resolution Time</div>
              <div style={{ fontSize: '1rem', fontWeight: 700 }}>{meta.estimated_resolution_time}</div>
            </div>
          </div>
        </div>
      )}

      {meta.requires_human && (
        <div className="glass-panel" style={{ marginTop: '1rem', borderColor: 'rgba(245, 158, 11, 0.15)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <FiAlertTriangle size={20} style={{ color: 'var(--warning-color)' }} />
            <span style={{ fontSize: '0.9rem', color: 'var(--text-secondary)' }}>This incident requires human review</span>
          </div>
        </div>
      )}
    </div>
  );
}



const TABS = [
  { key: 'overview', label: 'Overview', icon: FiActivity },
  { key: 'pipeline', label: 'Pipeline', icon: FiTerminal },
  { key: 'infrastructure', label: 'Infrastructure', icon: FiServer },
  { key: 'metrics', label: 'Metrics', icon: FiBarChart2 },
  { key: 'incidents', label: 'Incidents', icon: FiAlertTriangle },
  { key: 'ai-rca', label: 'AI Root Cause', icon: FiCpu },
];

const LOADING_MESSAGES = [
  'Connecting repository...',
  'Initializing DevFlow collectors...',
  'Fetching repository intelligence...',
  'Preparing dashboard...',
];

function LoadingState() {
  const [activeIdx, setActiveIdx] = useState(0);
  useEffect(() => {
    const t = setInterval(() => {
      setActiveIdx((i) => (i + 1) % LOADING_MESSAGES.length);
    }, 1500);
    return () => clearInterval(t);
  }, []);
  return (
    <div className="page-enter">
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '2rem', marginBottom: '1.5rem' }}>
        {[0,1,2,3].map(i => (
          <div key={i} className="skeleton skeleton-text" style={{ width: 80 + i * 20 }} />
        ))}
      </div>
      <div className="skeleton skeleton-card" style={{ height: 180, marginBottom: '1.25rem' }} />
      <div style={{ display: 'flex', gap: '0.25rem', marginBottom: '1.5rem' }}>
        {[1,2,3,4,5,6].map(i => <div key={i} className="skeleton" style={{ width: 100, height: 36, borderRadius: 'var(--radius-sm)' }} />)}
      </div>
      <div className="stat-grid" style={{ gridTemplateColumns: 'repeat(4, 1fr)' }}>
        {[1,2,3,4].map(i => <div key={i} className="skeleton skeleton-card" style={{ height: 100 }} />)}
      </div>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.75rem', marginTop: '2rem', padding: '1rem' }}>
        <div className="animate-spin" style={{ width: 18, height: 18, border: '2px solid rgba(139,92,246,0.2)', borderTopColor: 'var(--accent-violet)', borderRadius: '50%' }} />
        <span style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>{LOADING_MESSAGES[activeIdx]}</span>
      </div>
    </div>
  );
}

export default function RepositoryCommandCenter() {
  const { id } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const [overview, setOverview] = useState(null);
  const [healthScore, setHealthScore] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const tabParam = searchParams.get('tab');
  const activeTab = TABS.some((t) => t.key === tabParam) ? tabParam : 'overview';
  const setActiveTab = useCallback((tabKey) => {
    setSearchParams({ tab: tabKey }, { replace: true });
  }, [setSearchParams]);
  const [lastRefresh, setLastRefresh] = useState(null);
  const [deployNotice, setDeployNotice] = useState(null);
  const [deploying, setDeploying] = useState(false);
  const [repoDbId, setRepoDbId] = useState(null);
  const hasLoadedRef = useRef(false);

  const fetchData = useCallback(async (signal) => {
    try {
      const data = await projectService.getProjectOverview(id, signal ? { signal } : {});
      if (signal?.aborted) return;
      setOverview(data);
      hasLoadedRef.current = true;
      setError(null);
      setLastRefresh(new Date());
    } catch (err) {
      if (err?.name === 'CanceledError' || err?.code === 'ERR_CANCELED' || signal?.aborted) return;
      if (!hasLoadedRef.current) setError(err);
    }
  }, [id]);

  const fetchHealthScore = useCallback(async (signal) => {
    try {
      const hs = await getHealthScore(id, signal ? { signal } : {});
      if (signal?.aborted) return;
      setHealthScore(hs);
    } catch {
      // health score is non-critical
    }
  }, [id]);

  const fetchWithLoading = useCallback(async () => {
    try {
      setLoading(true);
      setDeployNotice(null);
      const [ov] = await Promise.all([
        projectService.getProjectOverview(id),
        fetchHealthScore(),
      ]);
      setOverview(ov);
      hasLoadedRef.current = true;
      setError(null);
      setLastRefresh(new Date());
    } catch (err) {
      if (!hasLoadedRef.current) setError(err);
    } finally {
      setLoading(false);
    }
  }, [id, fetchHealthScore]);

  const handleDeploy = useCallback(async () => {
    const branch = overview?.project?.default_branch || 'main';
    const name = overview?.project?.name || 'this project';
    if (!window.confirm(`Trigger a deployment of "${name}" on branch "${branch}" to production?`)) return;
    try {
      setDeploying(true);
      setDeployNotice(null);
      await deploymentService.createDeployment({
        project_id: Number(id),
        branch,
        commit_sha: '',
        environment: 'production',
      });
      setDeployNotice({ type: 'success', text: `Deployment triggered on branch "${branch}".` });
      toast.success(`Deployment triggered on branch "${branch}"`);
      await fetchData();
      setActiveTab('pipeline');
    } catch (err) {
      const msg = err?.response?.data?.msg || 'Failed to trigger deployment.';
      setDeployNotice({
        type: 'error',
        text: msg,
      });
      toast.error(msg);
    } finally {
      setDeploying(false);
    }
  }, [id, overview, fetchData, setActiveTab, toast]);

  useEffect(() => { (async () => { await fetchWithLoading(); })(); }, [fetchWithLoading]);

  const owner = overview?.project?.owner;
  const repoName = overview?.project?.name;
  const effectiveRepoDbId = owner && repoName ? repoDbId : null;
  useEffect(() => {
    if (!owner || !repoName) return undefined;
    let cancelled = false;
    githubService.getConnectedRepos()
      .then((list) => {
        if (cancelled) return;
        const match = (list || []).find((r) => r.owner === owner && r.name === repoName);
        setRepoDbId(match?.id || null);
      })
      .catch(() => { if (!cancelled) setRepoDbId(null); });
    return () => { cancelled = true; };
  }, [owner, repoName]);

  usePolling((signal) => {
    fetchData(signal);
    fetchHealthScore(signal);
  }, 30000);

  if (loading) return <LoadingState />;
  if (error) return <NetworkError error={error} onRetry={fetchWithLoading} />;
  if (!overview || !overview.project) {
    return (
      <div className="page-enter">
        <Breadcrumbs items={[
          { label: 'Dashboard', path: '/' },
          { label: 'Repositories', path: '/github/repos' },
          { label: 'Project' },
        ]} />
        <div className="empty-state" style={{ padding: '3rem' }}>
          <FiServer size={40} />
          <h3>Project not found</h3>
          <p style={{ marginTop: '0.5rem' }}>This project may have been disconnected or does not exist.</p>
          <button className="btn btn-primary" style={{ marginTop: '1rem' }} onClick={() => navigate('/github/repos')}>
            Back to Repositories
          </button>
        </div>
      </div>
    );
  }

  const p = overview.project;
  const gh = overview.github || {};
  const hs = healthScore || {};

  return (
    <div className="page-enter">
      <Breadcrumbs items={[
        { label: 'Dashboard', path: '/' },
        { label: 'Repositories', path: '/github/repos' },
        { label: p.name },
      ]} />

      {deployNotice && (
        <div
          role="status"
          style={{
            display: 'flex', alignItems: 'center', justifyContent: 'space-between',
            gap: '1rem', padding: '0.6rem 1rem', borderRadius: 'var(--radius-sm)',
            marginBottom: '1rem', fontSize: '0.85rem',
            background: deployNotice.type === 'success' ? 'rgba(16,185,129,0.12)' : 'rgba(239,68,68,0.12)',
            color: deployNotice.type === 'success' ? '#34d399' : '#f87171',
            border: `1px solid ${deployNotice.type === 'success' ? 'rgba(16,185,129,0.3)' : 'rgba(239,68,68,0.3)'}`,
          }}
        >
          <span>{deployNotice.text}</span>
          <button
            className="btn btn-ghost btn-sm"
            style={{ padding: '0.15rem 0.4rem', color: 'inherit' }}
            onClick={() => setDeployNotice(null)}
            aria-label="Dismiss"
          >×</button>
        </div>
      )}

      <div className="glass-panel repo-header-panel" style={{ marginTop: '0.75rem', marginBottom: '1.25rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '1.5rem', flexWrap: 'wrap' }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div className="repo-header-title-row">
              <h1 className="repo-name">{p.name}</h1>
              <span className={`badge ${p.visibility === 'private' ? 'neutral' : 'success'}`}>{p.visibility || 'public'}</span>
              <span className={`badge ${gh.connected && !gh.error ? 'connected' : 'neutral'}`}>
                {gh.connected && !gh.error ? 'Managed' : 'Disconnected'}
              </span>
            </div>
            <div className="repo-owner">{p.full_name || `${p.owner || '?'}/${p.name}`}</div>
            <div className="repo-header-meta" style={{ marginTop: '0.75rem' }}>
              {p.default_branch && (
                <div className="repo-meta-item"><FiGitBranch size={14} /> {p.default_branch}</div>
              )}
              {p.language && (
                <div className="repo-meta-item"><FiCode size={14} /> {p.language}</div>
              )}
              {gh.stars !== undefined && (
                <div className="repo-meta-item"><FiStar size={14} /> {gh.stars}</div>
              )}
              {p.html_url && (
                <a href={p.html_url} target="_blank" rel="noopener noreferrer" className="repo-meta-item" style={{ color: 'var(--accent-cyan)', textDecoration: 'none' }}>
                  <FiExternalLink size={14} /> GitHub
                </a>
              )}
              {effectiveRepoDbId && (
                <Link to={`/github/repos/${effectiveRepoDbId}`} className="repo-meta-item" style={{ color: 'var(--accent-cyan)', textDecoration: 'none' }}>
                  <FiGitBranch size={14} /> Repository
                </Link>
              )}
            </div>
          </div>
          <div style={{ textAlign: 'center' }}>
            <HealthScore
              score={hs.score ?? 0}
              trend={hs.trend ?? 'stable'}
              color={hs.color ?? '#6b7280'}
              label={hs.label ?? 'Unknown'}
              breakdown={hs.breakdown}
              weights={hs.weights}
            />
          </div>
        </div>

        {p.description && (
          <p className="repo-description" style={{ marginTop: '1rem' }}>{p.description}</p>
        )}

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '0.75rem' }}>
          <div className="repo-dates">
            {gh.latest_commit_date && <span><FiClock size={12} style={{ marginRight: '0.3rem', display: 'inline' }} /> Latest commit: {formatDateUtil(gh.latest_commit_date)}</span>}
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
            {lastRefresh && <span><FiRefreshCw size={11} style={{ marginRight: '0.2rem', display: 'inline' }} /> Updated {formatTimeUtil(lastRefresh)}</span>}
            <button className="btn btn-ghost btn-sm" onClick={fetchData} title="Refresh now" style={{ padding: '0.25rem' }}>
              <FiRefreshCw size={14} />
            </button>
          </div>
        </div>
      </div>

      <div className="tabs">
        {TABS.map(tab => (
          <button
            key={tab.key}
            className={`tab ${activeTab === tab.key ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.key)}
          >
            <tab.icon />
            <span>{tab.label}</span>
          </button>
        ))}
      </div>

      {activeTab === 'overview' && <OverviewTab overview={overview} />}
      {activeTab === 'pipeline' && <PipelineTab overview={overview} />}
      {activeTab === 'infrastructure' && <InfrastructureTab overview={overview} onDeploy={handleDeploy} deploying={deploying} />}
      {activeTab === 'metrics' && <MetricsTab overview={overview} />}
      {activeTab === 'incidents' && <IncidentsTab overview={overview} />}
      {activeTab === 'ai-rca' && <AiRcaTab overview={overview} />}
    </div>
  );
}