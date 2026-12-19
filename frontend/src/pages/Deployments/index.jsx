import { useState, useCallback, useRef, useMemo } from 'react';
import {
  FiPlay, FiCheckCircle, FiXCircle, FiRotateCcw,
  FiClock, FiBox, FiServer, FiRefreshCw,
  FiTerminal, FiArrowUp, FiLoader, FiFileText, FiSearch, FiDownload,
  FiZap, FiPlayCircle, FiGithub, FiCloud, FiTriangle, FiFilter,
  FiChevronDown,
} from 'react-icons/fi';
import * as deploymentService from '../../services/deploymentService';
import * as kubernetesService from '../../services/kubernetesService';
import * as projectService from '../../services/projectService';
import * as deploymentProviderService from '../../services/deploymentProviderService';
import { useToast } from '../../components/Notifications/toastContext';
import { ConfirmDialog } from '../../components/Common/ConfirmDialog';
import { DataTable } from '../../components/Tables/DataTable';
import { StatCard } from '../../components/Cards/StatCard';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { EmptyState } from '../../components/Common/EmptyState';
import { usePolling } from '../../hooks/usePolling';

export default function DeploymentCenter() {
  const toast = useToast();
  const [deployments, setDeployments] = useState([]);
  const [projects, setProjects] = useState([]);
  const [clusterDeployments, setClusterDeployments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [actionLoading, setActionLoading] = useState(false);
  const [confirmRollbackId, setConfirmRollbackId] = useState(null);
  const [showDeployForm, setShowDeployForm] = useState(false);
  const [showDemoDeploy, setShowDemoDeploy] = useState(false);
  
  // Provider filter state
  const [providerFilter, setProviderFilter] = useState('all');
  const [providerFilterOpen, setProviderFilterOpen] = useState(false);
  const [lastSyncTime, setLastSyncTime] = useState(null);
  const [syncLoading, setSyncLoading] = useState(false);

  const [selectedProject, setSelectedProject] = useState('');
  const [deployBranch, setDeployBranch] = useState('main');
  const [deployCommit, setDeployCommit] = useState('');
  const [deployEnv, setDeployEnv] = useState('dev');
  const [logViewDeployment, setLogViewDeployment] = useState(null);
  const [logs, setLogs] = useState([]);
  const [logLoading, setLogLoading] = useState(false);
  const [logSearch, setLogSearch] = useState('');
  const logRef = useRef(null);

  const fetchCombined = useCallback(async () => {
    setLoading(true);
    try {
      // Fetch both legacy deployments and provider deployments
      const [legacyResult, providerResult, projs, k8sDeps] = await Promise.all([
        deploymentService.getDeployments(),
        deploymentProviderService.getDeployments({ provider: providerFilter !== 'all' ? providerFilter : undefined }),
        projectService.getProjects().catch(() => []),
        kubernetesService.listDeployments({ namespace: 'devflow' }).catch(() => []),
      ]);
      
      // Merge deployments, avoiding duplicates by external ID
      const allDeployments = [...legacyResult, ...(providerResult.deployments || [])];
      // Sort by created_at descending
      allDeployments.sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0));
      
      setDeployments(allDeployments);
      setProjects(projs);
      setClusterDeployments(k8sDeps.deployments || k8sDeps || []);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [providerFilter]);

  // Dynamic polling: 5s when active deployment, 15s otherwise
  const activeDeployments = useMemo(() => 
    deployments.filter(d => ['queued', 'building', 'deploying', 'in_progress'].includes(d.status))
  , [deployments]);

  usePolling(fetchCombined, activeDeployments.length > 0 ? 5000 : 15000);

  const runningDeploy = activeDeployments[0];

  const handleDeploy = async () => {
    if (!selectedProject) return;
    setActionLoading(true);
    try {
      await deploymentService.createDeployment({
        project_id: parseInt(selectedProject, 10),
        branch: deployBranch,
        commit_sha: deployCommit,
        environment: deployEnv,
      });
      toast.success(`Deployment triggered (${deployEnv} · ${deployBranch})`);
      setShowDeployForm(false);
      setDeployCommit('');
      await fetchCombined();
    } catch (err) {
      toast.error(err?.response?.data?.msg || 'Failed to trigger deployment');
      setError(err);
    } finally {
      setActionLoading(false);
    }
  };

  const handleDemoDeploy = async () => {
    if (!selectedProject) return;
    setActionLoading(true);
    try {
      await deploymentService.createDeployment({
        project_id: parseInt(selectedProject, 10),
        branch: deployBranch || 'main',
        commit_sha: 'demo_' + Date.now().toString(36),
        environment: deployEnv,
        demo_mode: true,
        force_failure: false,
      });
      toast.success(`Demo deployment triggered (${deployEnv} · SIMULATED)`);
      setShowDemoDeploy(false);
      await fetchCombined();
    } catch (err) {
      toast.error(err?.response?.data?.msg || 'Failed to trigger demo deployment');
      setError(err);
    } finally {
      setActionLoading(false);
    }
  };

  const handleSyncProviders = async () => {
    setSyncLoading(true);
    try {
      await deploymentProviderService.syncDeployments({ provider: 'all' });
      setLastSyncTime(new Date().toISOString());
      toast.success('Provider deployments synced');
      await fetchCombined();
    } catch {
      toast.error('Failed to sync provider deployments');
    } finally {
      setSyncLoading(false);
    }
  };

  const handleRollback = async (deployId) => {
    setActionLoading(true);
    try {
      await deploymentService.rollbackDeployment(deployId);
      toast.success(`Rollback triggered for deployment #${deployId}`);
      setConfirmRollbackId(null);
      await fetchCombined();
    } catch (err) {
      toast.error(err?.response?.data?.msg || 'Rollback failed');
      setError(err);
    } finally {
      setActionLoading(false);
    }
  };

  const fetchLogs = async (deploymentId) => {
    setLogLoading(true);
    setLogViewDeployment(deploymentId);
    setLogSearch('');
    try {
      const data = await deploymentService.getDeploymentLogs(deploymentId);
      setLogs(data.logs || []);
    } catch {
      setLogs([]);
    } finally {
      setLogLoading(false);
    }
    setTimeout(() => logRef.current?.scrollIntoView({ behavior: 'smooth' }), 100);
  };

  const closeLogs = () => {
    setLogViewDeployment(null);
    setLogs([]);
    setLogSearch('');
  };

  const downloadLogs = () => {
    const text = logs.map(l => `[${l.stage}] ${l.message}`).join('\n');
    const blob = new Blob([text], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = `deployment-${logViewDeployment}-logs.txt`;
    a.click(); URL.revokeObjectURL(url);
  };

  const statusIcon = (status) => {
    switch (status) {
      case 'success': return <FiCheckCircle size={14} />;
      case 'failed': return <FiXCircle size={14} />;
      case 'rolled_back': return <FiArrowUp size={14} />;
      case 'queued':
      case 'building':
      case 'deploying':
      case 'in_progress': return <FiLoader size={14} className="spin" />;
      default: return <FiClock size={14} />;
    }
  };

  const statusBadge = (status) => {
    const map = {
      'success': 'success',
      'failed': 'danger',
      'rolled_back': 'warning',
      'queued': 'neutral',
      'building': 'warning',
      'deploying': 'warning',
      'in_progress': 'warning',
      'ready': 'success',
      'error': 'danger',
      'canceled': 'neutral',
      'cancelled': 'neutral',
    };
    return (
      <span className={`badge ${map[status] || 'neutral'}`}>
        {statusIcon(status)}
        {status.replace('_', ' ')}
      </span>
    );
  };

  const providerBadge = (provider) => {
    const styles = {
      github_actions: { icon: FiGithub, color: 'var(--accent-violet)', label: 'GitHub Actions' },
      render: { icon: FiCloud, color: 'var(--accent-cyan)', label: 'Render' },
      vercel: { icon: FiTriangle, color: 'var(--accent-violet)', label: 'Vercel' },
      kubernetes: { icon: FiServer, color: 'var(--accent-blue)', label: 'Kubernetes' },
      simulated: { icon: FiZap, color: 'var(--accent-amber)', label: 'Simulated' },
    };
    const style = styles[provider] || { icon: FiBox, color: 'var(--text-secondary)', label: provider };
    const Icon = style.icon;
    return (
      <span className="badge neutral" style={{ backgroundColor: `${style.color}20`, color: style.color, display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}>
        <Icon size={10} />
        {style.label}
      </span>
    );
  };

  const formatTime = (ts) => {
    if (!ts) return '—';
    const d = new Date(ts);
    return d.toLocaleString();
  };

  const formatDuration = (seconds) => {
    if (seconds === null || seconds === undefined) return '—';
    if (seconds < 60) return `${Math.round(seconds)}s`;
    if (seconds < 3600) return `${Math.round(seconds / 60)}m ${Math.round(seconds % 60)}s`;
    return `${Math.round(seconds / 3600)}h ${Math.round((seconds % 3600) / 60)}m`;
  };

  const columns = [
    {
      key: 'id', label: 'ID',
      style: { color: 'var(--text-secondary)', fontFamily: 'var(--mono-font)', fontSize: '0.8rem' },
      render: (row) => row.id || `#${row.deployment_id}`,
    },
    {
      key: 'provider', label: 'Provider',
      style: { width: '120px' },
      render: (row) => providerBadge(row.provider),
    },
    {
      key: 'commit_sha', label: 'Commit',
      style: { fontFamily: 'var(--mono-font)', fontSize: '0.8rem' },
      render: (row) => row.commit_sha ? (
        <span title={row.commit_sha}>{row.commit_sha.substring(0, 7)}</span>
      ) : '—',
    },
    { key: 'branch', label: 'Branch', render: (row) => (
      <span className="badge neutral">{row.branch || '—'}</span>
    )},
    { key: 'environment', label: 'Env', render: (row) => (
      <span className="badge neutral">{row.environment || '—'}</span>
    )},
    { key: 'status', label: 'Status', render: (row) => statusBadge(row.status) },
    {
      key: 'created_at', label: 'Created',
      style: { color: 'var(--text-secondary)', fontSize: '0.8rem' },
      render: (row) => formatTime(row.created_at || row.started_at),
    },
    {
      key: 'duration', label: 'Duration',
      style: { color: 'var(--text-secondary)', fontSize: '0.8rem' },
      render: (row) => formatDuration(row.duration_seconds),
    },
    { key: 'triggered_by', label: 'Triggered By', style: { color: 'var(--text-secondary)' }, render: (row) => row.actor_login || row.created_by || row.creator || row.triggered_by || '—' },
    {
      key: 'actions', label: 'Actions',
      render: (row) => (
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          {row.provider === 'github_actions' && row.html_url && (
            <a href={row.html_url} target="_blank" rel="noopener noreferrer" className="btn btn-ghost btn-sm" title="Open in GitHub">
              <FiGithub size={14} />
            </a>
          )}
          {row.provider === 'render' && row.dashboard_url && (
            <a href={row.dashboard_url} target="_blank" rel="noopener noreferrer" className="btn btn-ghost btn-sm" title="Open in Render">
              <FiCloud size={14} />
            </a>
          )}
          {row.provider === 'vercel' && row.inspector_url && (
            <a href={row.inspector_url} target="_blank" rel="noopener noreferrer" className="btn btn-ghost btn-sm" title="Open in Vercel">
              <FiTriangle size={14} />
            </a>
          )}
          {row.provider !== 'github_actions' && row.provider !== 'render' && row.provider !== 'vercel' && (
            <button
              className="btn btn-ghost btn-sm"
              onClick={() => fetchLogs(row.id)}
              title="View Logs"
            >
              <FiFileText size={14} />
            </button>
          )}
          {(row.status === 'failed' || row.status === 'error') && row.provider !== 'simulated' && (
            <button
              className="btn btn-danger btn-sm"
              onClick={() => setConfirmRollbackId(row.id)}
              disabled={actionLoading}
              title="Rollback"
            >
              <FiRotateCcw size={14} />
            </button>
          )}
          {(row.status === 'success' || row.status === 'ready') && (row.rollback_available || row.provider !== 'github_actions') && (
            <button
              className="btn btn-ghost btn-sm"
              onClick={() => setConfirmRollbackId(row.id)}
              disabled={actionLoading}
              title="Rollback"
            >
              <FiRotateCcw size={14} />
            </button>
          )}
        </div>
      ),
    },
  ];

  const providerFilters = [
    { value: 'all', label: 'All', icon: FiBox },
    { value: 'github_actions', label: 'GitHub Actions', icon: FiGithub },
    { value: 'render', label: 'Render', icon: FiCloud },
    { value: 'vercel', label: 'Vercel', icon: FiTriangle },
    { value: 'kubernetes', label: 'Kubernetes', icon: FiServer },
    { value: 'simulated', label: 'Simulated', icon: FiZap },
  ];

  if (loading) return <LoadingSpinner text="Loading deployment center..." />;
  if (error && !deployments.length) return <NetworkError error={error} onRetry={fetchCombined} />;

  // Get latest status per provider
  const latestGithub = deployments.find(d => d.provider === 'github_actions');
  const latestRender = deployments.find(d => d.provider === 'render');
  const latestVercel = deployments.find(d => d.provider === 'vercel');

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Deployment Center</h1>
          <p className="page-subtitle">
            Orchestrate CI/CD pipelines and manage application rollouts across providers.
          </p>
        </div>
        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
          {runningDeploy && (
            <span style={{ color: 'var(--accent-cyan)', fontSize: '0.85rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <FiLoader className="spin" size={14} />
              Deployment in progress...
            </span>
          )}
          <button className="btn btn-primary" onClick={() => setShowDeployForm(!showDeployForm)} disabled={actionLoading}>
            <FiPlay size={18} /> New Deployment
          </button>
          <button className="btn btn-secondary" onClick={() => setShowDemoDeploy(!showDemoDeploy)} disabled={actionLoading}>
            <FiZap size={18} /> Deploy Demo
          </button>
          <button className="btn btn-ghost" onClick={handleSyncProviders} disabled={loading || syncLoading}>
            {syncLoading ? <FiLoader className="spin" size={16} /> : <><FiRefreshCw size={16} /> Sync</>}
          </button>
          <button className="btn btn-ghost" onClick={fetchCombined} disabled={loading}>
            <FiRefreshCw size={16} className={loading ? 'spin' : ''} />
          </button>
        </div>
      </div>

      {error && <NetworkError error={error} onRetry={fetchCombined} />}

      {showDeployForm && (
        <div className="glass-panel" style={{ padding: '1.5rem', marginBottom: '1.5rem' }}>
          <h3 style={{ marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiTerminal size={18} /> New Deployment
          </h3>
          <div className="grid-2-cols" style={{ gap: '1rem', marginBottom: '1rem' }}>
            <div className="input-group">
              <label>Project</label>
              <select value={selectedProject} onChange={e => setSelectedProject(e.target.value)}>
                <option value="">Select project...</option>
                {projects.map(p => (
                  <option key={p.id} value={p.id}>{p.full_name}</option>
                ))}
              </select>
            </div>
            <div className="input-group">
              <label>Environment</label>
              <select value={deployEnv} onChange={e => setDeployEnv(e.target.value)}>
                <option value="dev">Development</option>
                <option value="staging">Staging</option>
                <option value="prod">Production</option>
              </select>
            </div>
            <div className="input-group">
              <label>Branch</label>
              <input type="text" value={deployBranch} onChange={e => setDeployBranch(e.target.value)} placeholder="main" />
            </div>
            <div className="input-group">
              <label>Commit SHA</label>
              <input type="text" value={deployCommit} onChange={e => setDeployCommit(e.target.value)} placeholder="Latest commit (leave empty for latest)" />
            </div>
          </div>
          <div style={{ display: 'flex', gap: '0.75rem' }}>
            <button className="btn btn-primary" onClick={handleDeploy} disabled={actionLoading || !selectedProject}>
              {actionLoading ? <><FiLoader className="spin" size={16} /> Deploying...</> : <><FiPlay size={16} /> Deploy</>}
            </button>
            <button className="btn btn-ghost" onClick={() => setShowDeployForm(false)}>Cancel</button>
          </div>
        </div>
      )}

      {showDemoDeploy && (
        <div className="glass-panel" style={{ padding: '1.5rem', marginBottom: '1.5rem', borderColor: 'var(--accent-cyan)', background: 'rgba(6, 182, 212, 0.05)' }}>
          <h3 style={{ marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiZap size={18} style={{ color: 'var(--accent-cyan)' }} /> Deploy Demo <span className="badge" style={{ background: 'var(--accent-cyan)', color: '#000' }}>SIMULATED</span>
          </h3>
          <div style={{ marginBottom: '1rem', padding: '0.75rem', background: 'rgba(6, 182, 212, 0.1)', borderRadius: 'var(--radius-sm)' }}>
            <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--accent-cyan)' }}>
              This creates a simulated SUCCESS deployment with staged logs. No actual CI/CD is triggered.
            </p>
          </div>
          <div className="grid-2-cols" style={{ gap: '1rem', marginBottom: '1rem' }}>
            <div className="input-group">
              <label>Project</label>
              <select value={selectedProject} onChange={e => setSelectedProject(e.target.value)}>
                <option value="">Select project...</option>
                {projects.map(p => (
                  <option key={p.id} value={p.id}>{p.full_name}</option>
                ))}
              </select>
            </div>
            <div className="input-group">
              <label>Environment</label>
              <select value={deployEnv} onChange={e => setDeployEnv(e.target.value)}>
                <option value="dev">Development</option>
                <option value="staging">Staging</option>
                <option value="prod">Production</option>
              </select>
            </div>
          </div>
          <div style={{ display: 'flex', gap: '0.75rem' }}>
            <button className="btn btn-secondary" onClick={handleDemoDeploy} disabled={actionLoading || !selectedProject}>
              {actionLoading ? <><FiLoader className="spin" size={16} /> Deploying Demo...</> : <><FiPlayCircle size={16} /> Deploy Demo</>}
            </button>
            <button className="btn btn-ghost" onClick={() => setShowDemoDeploy(false)}>Cancel</button>
          </div>
        </div>
      )}

      {/* Provider Status Cards */}
      <div className="stat-grid" style={{ marginBottom: '1.5rem' }}>
        <StatCard
          icon={FiGithub}
          label="GitHub Actions"
          value={latestGithub?.status || '—'}
          color={latestGithub?.status === 'success' ? 'green' : latestGithub?.status === 'failed' ? 'red' : latestGithub?.status === 'in_progress' ? 'blue' : 'violet'}
          subtitle={latestGithub ? `Run #${latestGithub.run_number} · ${formatTime(latestGithub.created_at)}` : 'Not synced'}
        />
        <StatCard
          icon={FiCloud}
          label="Render Backend"
          value={latestRender?.status || '—'}
          color={latestRender?.status === 'success' ? 'green' : latestRender?.status === 'failed' ? 'red' : latestRender?.status === 'building' ? 'blue' : 'cyan'}
          subtitle={latestRender ? `Deploy ${latestRender.deploy_id?.substring(0,8)} · ${formatTime(latestRender.created_at)}` : 'Not configured'}
        />
        <StatCard
          icon={FiTriangle}
          label="Vercel Frontend"
          value={latestVercel?.status || '—'}
          color={latestVercel?.status === 'success' || latestVercel?.status === 'ready' ? 'green' : latestVercel?.status === 'failed' || latestVercel?.status === 'error' ? 'red' : latestVercel?.status === 'building' ? 'blue' : 'violet'}
          subtitle={latestVercel ? `Deploy ${latestVercel.deployment_id?.substring(0,8)} · ${formatTime(latestVercel.created_at)}` : 'Not configured'}
        />
        <StatCard
          icon={FiServer}
          label="K8s Deployments"
          value={Array.isArray(clusterDeployments) ? clusterDeployments.length : 0}
          color="cyan"
          subtitle="Active cluster deployments"
        />
      </div>

      {/* Provider Filter */}
      <div className="glass-panel" style={{ padding: '1rem 1.5rem', marginBottom: '1.5rem', display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--text-secondary)', fontSize: '0.85rem' }}>
          <FiFilter size={14} /> Filter by Provider:
        </div>
        <div style={{ position: 'relative', display: 'flex', gap: '0.25rem' }}>
          <button 
            className={`btn btn-sm ${providerFilterOpen ? 'btn-primary' : 'btn-ghost'}`}
            onClick={() => setProviderFilterOpen(!providerFilterOpen)}
            style={{ borderRadius: 'var(--radius-sm) 0 0 var(--radius-sm)' }}
          >
            <FiChevronDown size={12} />
          </button>
          {providerFilters.map(p => (
            <button
              key={p.value}
              className={`btn btn-sm ${providerFilter === p.value ? 'btn-primary' : 'btn-ghost'}`}
              onClick={() => { setProviderFilter(p.value); setProviderFilterOpen(false); fetchCombined(); }}
              style={{ 
                borderRadius: p.value === providerFilters[providerFilters.length - 1].value ? '0 var(--radius-sm) var(--radius-sm) 0' : '0',
                borderLeft: 'none',
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.3rem',
                padding: '0.4rem 0.75rem',
              }}
            >
              <p.icon size={12} />
              {p.label}
            </button>
          ))}
        </div>
        {lastSyncTime && (
          <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem', marginLeft: 'auto' }}>
            Last sync: {formatTime(lastSyncTime)}
          </span>
        )}
      </div>

      {clusterDeployments.length > 0 && (
        <div className="glass-panel" style={{ padding: '1rem 1.5rem', marginBottom: '1.5rem' }}>
          <h4 style={{ marginBottom: '0.75rem', color: 'var(--text-secondary)', fontSize: '0.85rem', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            <FiServer size={14} style={{ marginRight: '0.4rem', verticalAlign: 'middle' }} />
            Kubernetes Deployments
          </h4>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem' }}>
            {(Array.isArray(clusterDeployments) ? clusterDeployments : []).map(dep => (
              <div key={`${dep.namespace}-${dep.name}`} style={{
                background: 'var(--bg-deep)', borderRadius: 'var(--radius-sm)',
                padding: '0.75rem 1rem', minWidth: '200px', flex: '1 1 auto',
              }}>
                <div style={{ color: 'var(--text-primary)', fontWeight: 600, fontSize: '0.9rem' }}>
                  {dep.name}
                </div>
                <div style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>
                  {dep.namespace}
                </div>
                <div style={{ marginTop: '0.4rem', display: 'flex', gap: '0.75rem', fontSize: '0.8rem' }}>
                  <span style={{ color: 'var(--success-color)' }}>
                    {dep.ready_replicas}/{dep.replicas} ready
                  </span>
                  <span style={{ color: 'var(--text-secondary)' }}>
                    {dep.available_replicas || 0} available
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="page-header" style={{ marginTop: '1rem' }}>
        <h2 style={{ fontSize: '1.1rem', fontWeight: 600 }}>Deployment History</h2>
      </div>

      {!deployments.length ? (
        <EmptyState
          message="No deployments found"
          description="Trigger your first deployment or sync provider deployments to see history here."
          action={{ label: 'Sync Providers', onClick: handleSyncProviders }}
        />
      ) : (
        <DataTable columns={columns} data={deployments} />
      )}

      {logViewDeployment && (
        <div ref={logRef} className="glass-panel" style={{ marginTop: '1rem', padding: 0, overflow: 'hidden' }}>
          <div style={{ padding: '0.75rem 1rem', background: 'rgba(0,0,0,0.2)', borderBottom: '1px solid rgba(255,255,255,0.05)', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <FiTerminal size={16} />
            <span style={{ fontWeight: 600, fontSize: '0.9rem', flex: 1 }}>
              Deployment Logs #{logViewDeployment}
            </span>
            <div style={{ position: 'relative', flex: 1, maxWidth: '300px' }}>
              <FiSearch size={14} style={{ position: 'absolute', left: 8, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-secondary)' }} />
              <input
                type="text"
                value={logSearch}
                onChange={e => setLogSearch(e.target.value)}
                placeholder="Search logs..."
                style={{ padding: '0.4rem 0.75rem 0.4rem 1.75rem', height: 30, fontSize: '0.8rem', width: '100%', background: 'var(--bg-deep)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 'var(--radius-sm)', color: 'var(--text-primary)' }}
              />
            </div>
            <button className="btn btn-ghost btn-sm" onClick={downloadLogs} title="Download logs">
              <FiDownload size={14} />
            </button>
            <button className="btn btn-ghost btn-sm" onClick={closeLogs} title="Close">
              <FiXCircle size={14} />
            </button>
          </div>
          <div className="terminal-window" style={{ border: 'none', borderRadius: 0, boxShadow: 'none', maxHeight: '400px', overflow: 'auto' }}>
            {logLoading ? (
              <div style={{ color: 'var(--text-secondary)', fontStyle: 'italic', padding: '2rem', textAlign: 'center' }}>Loading logs...</div>
            ) : logs.length === 0 ? (
              <div style={{ color: 'var(--text-secondary)', fontStyle: 'italic', padding: '2rem', textAlign: 'center' }}>No logs available for this deployment.</div>
            ) : (
              logs.filter(l => !logSearch || (l.message || '').toLowerCase().includes(logSearch.toLowerCase()) || (l.stage || '').toLowerCase().includes(logSearch.toLowerCase()))
                .map((log, i) => (
                  <div key={i} className={`terminal-line ${log.message.includes('error') || log.message.includes('failed') ? 'terminal-error' : log.message.includes('warn') ? 'terminal-warn' : 'terminal-info'}`}>
                    <span style={{ color: '#64748b', marginRight: '0.5rem' }}>[{log.stage}]</span>
                    {log.message}
                  </div>
                ))
            )}
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(confirmRollbackId)}
        title="Rollback Deployment"
        message={`Roll back deployment #${confirmRollbackId} to the previous stable revision?`}
        confirmLabel="Rollback"
        variant="danger"
        loading={actionLoading}
        onConfirm={() => handleRollback(confirmRollbackId)}
        onCancel={() => setConfirmRollbackId(null)}
      />
    </div>
  );
}