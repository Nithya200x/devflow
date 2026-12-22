import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { memo } from 'react';
import {
  FiBox, FiServer, FiDatabase, FiAlertTriangle, FiCpu, FiGithub, FiActivity,
  FiGitBranch, FiBarChart2, FiShield, FiLayers
} from 'react-icons/fi';
import { useAuth } from '../../hooks/useAuth';
import { formatDate } from '../../utils/helpers';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { StatusBadge } from '../../components/Common/StatusBadge';
import { getStatusColor } from '../../components/Common/statusUtils';
import * as githubService from '../../services/githubService';
import * as projectService from '../../services/projectService';
import * as kubernetesService from '../../services/kubernetesService';
import * as dockerService from '../../services/dockerService';
import * as prometheusService from '../../services/prometheusService';
import * as grafanaService from '../../services/grafanaService';
import * as alertmanagerService from '../../services/alertmanagerService';
import * as diagnosticsService from '../../services/diagnosticsService';
import * as orchestrationService from '../../services/orchestrationService';
import { listHealthScores } from '../../services/repositoryHealthService';
import HealthScore from '../../components/Common/HealthScore';
import { buildServiceHealth, HEALTHY_STATUSES } from '../../utils/healthAggregation';

const HEALTH_SERVICES = [
  { key: 'backend', label: 'Backend API', icon: FiServer },
  { key: 'database', label: 'Database', icon: FiDatabase },
  { key: 'github', label: 'GitHub', icon: FiGithub },
  { key: 'docker', label: 'Docker', icon: FiBox },
  { key: 'kubernetes', label: 'Kubernetes', icon: FiServer },
  { key: 'prometheus', label: 'Prometheus', icon: FiBarChart2 },
  { key: 'grafana', label: 'Grafana', icon: FiActivity },
  { key: 'alertmanager', label: 'Alertmanager', icon: FiAlertTriangle },
  { key: 'groq', label: 'Groq AI', icon: FiCpu },
];

// Memoized stat cards to prevent unnecessary re-renders when parent state changes.
const StatCard = memo(({ icon: Icon, color, title, value, trend, trendType, onClick }) => (
  <div
    className="glass-panel stat-card card-hover"
    style={{ cursor: onClick ? 'pointer' : 'default' }}
    onClick={onClick}
  >
    <div className={`stat-icon-wrap ${color}`}><Icon size={22} /></div>
    <div className="stat-body">
      <h3 title={title}>{title}</h3>
      <p>{value}</p>
      {trend !== undefined && (
        <div className={`stat-trend ${trendType || 'up'}`}>
          <FiActivity size={12} /> {trend}
        </div>
      )}
    </div>
  </div>
));
StatCard.displayName = 'StatCard';

const HealthStatusItem = memo(({ name, icon: Icon, status }) => (
  <div className="glass-panel" style={{ padding: '0.75rem 1rem', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
    <Icon size={18} style={{ color: getStatusColor(status) }} />
    <div style={{ flex: 1, minWidth: 0 }}>
      <div style={{ fontWeight: 600, fontSize: '0.85rem' }}>{name}</div>
      <StatusBadge status={status || 'not_configured'} className="card-badge" style={{ fontSize: '0.65rem' }} />
    </div>
  </div>
));
HealthStatusItem.displayName = 'HealthStatusItem';

const ActivityRow = memo(({ dot: Dot, color, text, time }) => (
  <div className="activity-row">
    <div className={`activity-dot ${color}`}><Dot size={14} /></div>
    <div className="activity-desc">
      <div className="activity-text">{text}</div>
      <div className="activity-time">{time}</div>
    </div>
  </div>
));
ActivityRow.displayName = 'ActivityRow';

const RepoListItem = memo(({ p, onClick }) => (
  <div
    key={p.id}
    className="card-hover"
    onClick={onClick}
    style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 1rem', borderRadius: 'var(--radius-md)', background: 'rgba(255,255,255,0.02)', border: '1px solid rgba(255,255,255,0.04)' }}
  >
    <div>
      <div className="text-truncate" style={{ fontWeight: 600, fontSize: '0.9rem' }}>{p.name}</div>
      <div className="text-truncate" style={{ color: 'var(--text-secondary)', fontSize: '0.78rem' }}>{p.full_name}</div>
    </div>
    <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
      {p.language && <span className="badge neutral" style={{ fontSize: '0.6rem' }}>{p.language}</span>}
      <FiLayers size={14} style={{ color: 'var(--accent-blue)' }} />
    </div>
  </div>
));
RepoListItem.displayName = 'RepoListItem';

export default function Dashboard() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [projects, setProjects] = useState([]);
  const [incidents, setIncidents] = useState([]);
  const [analyses, setAnalyses] = useState([]);
  const [ghStatus, setGhStatus] = useState(null);
  const [serviceHealth, setServiceHealth] = useState({});
  const [healthScores, setHealthScores] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [now] = useState(new Date());

  const hour = now.getHours();
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
  const username = user?.name || user?.username || 'User';

  const fetchAll = useCallback(async () => {
    try {
      const [
        pData, incData, gh, analysisData,
        ghHealth, dockerHealth, k8sHealth,
        promHealth, grafanaHealth, amHealth, diagResult, hsData,
      ] = await Promise.all([
        projectService.getProjects().catch(() => []),
        orchestrationService.getIncidents().catch(() => []),
        githubService.getGitHubDashboard().catch(() => null),
        orchestrationService.listDbAnalyses().catch(() => ({ analyses: [] })),
        githubService.getGitHubStatus().catch(() => null),
        dockerService.getDockerHealth().catch(() => null),
        kubernetesService.getKubernetesHealth().catch(() => null),
        prometheusService.getPrometheusHealth().catch(() => null),
        grafanaService.getGrafanaHealth().catch(() => null),
        alertmanagerService.getAlertmanagerHealth().catch(() => null),
        diagnosticsService.runDiagnostics().catch(() => null),
        listHealthScores().catch(() => ({ scores: [] })),
      ]);
      const aiResult = diagResult?.results?.find(r => r.key === 'ai');

      setProjects(Array.isArray(pData) ? pData : []);
      setIncidents(Array.isArray(incData) ? incData : []);
      setGhStatus(gh);
      setAnalyses(analysisData?.analyses || []);

      setHealthScores(Array.isArray(hsData?.scores) ? hsData.scores : []);

      setServiceHealth(buildServiceHealth({
        ghHealth,
        dockerHealth,
        k8sHealth,
        promHealth,
        grafanaHealth,
        amHealth,
        aiResult,
        diagResult,
      }));

      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { (async () => { await fetchAll(); })(); }, [fetchAll]);

  if (loading) return <LoadingSpinner />;
  if (error) return <NetworkError error={error} onRetry={fetchAll} />;

  const openIncidents = incidents.filter(i => i.status === 'open' || i.status === 'investigating').length;
  const connectedRepos = ghStatus?.connected_repos || projects.length;
  const aiFixes = analyses.length;

  const healthyCount = Object.values(serviceHealth).filter(s => HEALTHY_STATUSES.has(String(s).toLowerCase())).length;

  const recentIncidents = incidents.slice(0, 5);
  const recentAnalyses = analyses.slice(0, 3);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">{greeting}, {username}</h1>
          <p className="page-subtitle">DevFlow Command Center · Platform Status Overview</p>
        </div>
      </div>

      <div className="stat-grid stagger-children">
        <StatCard
          icon={FiGitBranch}
          color="blue"
          title="Connected repositories"
          value={connectedRepos}
          trend={connectedRepos > 0 ? 'Operational' : 'No repositories connected'}
          trendType={connectedRepos > 0 ? 'up' : 'neutral'}
          onClick={() => navigate('/repositories')}
        />
        <StatCard
          icon={FiServer}
          color="green"
          title="Healthy Services"
          value={`${healthyCount}/${Object.keys(serviceHealth).length || 9}`}
          trend="Live health check"
          trendType="up"
          onClick={() => navigate('/monitoring')}
        />
        <StatCard
          icon={FiAlertTriangle}
          color="red"
          title="Active Incidents"
          value={openIncidents}
          trend={openIncidents > 0 ? 'Needs attention' : 'All clear'}
          trendType={openIncidents > 0 ? 'down' : 'up'}
          onClick={() => navigate('/orchestration/incidents')}
        />
        <StatCard
          icon={FiCpu}
          color="violet"
          title="AI analyses (all time)"
          value={aiFixes}
          trend={aiFixes > 0 ? 'Groq LLM active' : 'No AI analyses yet'}
          trendType={aiFixes > 0 ? 'up' : 'neutral'}
          onClick={() => navigate('/orchestration/root-cause')}
        />
      </div>

      <div className="grid-2-cols" style={{ marginBottom: '1.25rem' }}>
        <div>
          <div className="glass-panel" style={{ marginBottom: '1.25rem' }}>
            <div className="card-header">
              <FiShield size={16} />
              <h3>System Health Matrix</h3>
            </div>
            <div className="health-matrix">
              {HEALTH_SERVICES.map(svc => (
                <HealthStatusItem key={svc.key} name={svc.label} icon={svc.icon} status={serviceHealth[svc.key]} />
              ))}
            </div>
          </div>

          {healthScores.length > 0 && (
            <div className="glass-panel" style={{ marginBottom: '1.25rem' }}>
              <div className="card-header">
                <FiShield size={16} />
                <h3>Repository Health Scores</h3>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                {healthScores.slice(0, 4).map(s => {
                  const hasEvidence = s.has_evidence !== false;
                  const displayScore = hasEvidence && s.score !== null ? s.score : '—';
                  const displayLabel = hasEvidence ? s.label : 'Insufficient Data';
                  const displayColor = hasEvidence ? s.color : '#6b7280';
                  const displayTrend = hasEvidence ? s.trend : 'unknown';
                  const trendBadge = hasEvidence ? s.trend : 'unknown';
                  const trendColor = trendBadge === 'improving' ? 'success' : trendBadge === 'degrading' ? 'danger' : trendBadge === 'unknown' ? 'neutral' : 'neutral';
                  
                  return (
                    <div key={s.project_id} className="card-hover"
                      onClick={() => navigate(`/repositories/${s.project_id}`)}
                      style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.5rem 0.75rem', borderRadius: 'var(--radius-md)', background: 'rgba(255,255,255,0.02)' }}>
                    <HealthScore
                      score={displayScore} trend={displayTrend} color={displayColor}
                      label={displayLabel} size="sm"
                    />
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div className="text-truncate" style={{ fontWeight: 600, fontSize: '0.85rem' }}>{s.project_name}</div>
                      <div className="text-truncate" style={{ color: 'var(--text-secondary)', fontSize: '0.72rem' }}>{s.full_name}</div>
                    </div>
                    <span className={`badge ${trendColor}`} style={{ fontSize: '0.6rem' }}>{trendBadge}</span>
                  </div>
                )})}
              </div>
            </div>
          )}

          <div className="glass-panel card-hover" onClick={() => navigate('/monitoring/alerts')}>
            <div className="card-header" style={{ marginBottom: '0.75rem' }}>
              <FiAlertTriangle size={16} />
              <h3>Alert Summary</h3>
            </div>
            <div style={{ display: 'flex', gap: '1.5rem' }}>
              <div style={{ textAlign: 'center' }}>
                <div style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--text-primary)' }}>{incidents.length}</div>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Incidents</div>
              </div>
              <div style={{ textAlign: 'center' }}>
                <div style={{ fontSize: '1.5rem', fontWeight: 700, color: openIncidents > 0 ? '#ef4444' : '#22c55e' }}>{openIncidents}</div>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Active</div>
              </div>
              <div style={{ textAlign: 'center' }}>
                <div style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--text-primary)' }}>{connectedRepos}</div>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Repositories</div>
              </div>
              <div style={{ textAlign: 'center' }}>
                <div style={{ fontSize: '1.5rem', fontWeight: 700, color: '#a855f7' }}>{aiFixes}</div>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>AI Fixes</div>
              </div>
            </div>
          </div>
        </div>

        <div className="glass-panel">
          <div className="card-header">
            <FiActivity size={16} />
            <h3>Recent Activity</h3>
          </div>
          <div className="activity-feed">
            {ghStatus?.latest_commit && (
              <ActivityRow
                dot={FiGitBranch}
                color="blue"
                text={ghStatus.latest_commit.message || 'Commit pushed'}
                time={`${ghStatus.latest_commit.repo || 'Repository'} · Just now`}
              />
            )}

            {recentAnalyses.map((a, i) => (
              <ActivityRow
                key={i}
                dot={FiCpu}
                color="violet"
                text={`AI RCA generated · ${a.root_cause || 'Analysis complete'}`}
                time={`Incident ${a.incident_id} · ${a.analyzed_at ? formatDate(a.analyzed_at) : 'Recently'}`}
              />
            ))}

            {recentIncidents.map((inc, i) => {
              const severity = inc.severity || 'medium';
              const color = severity === 'critical' || severity === 'high' ? 'red' : severity === 'medium' ? 'amber' : 'green';
              const badge = severity === 'critical' || severity === 'high' ? 'danger' : severity === 'medium' ? 'warning' : 'success';
              return (
                <ActivityRow
                  key={i}
                  dot={FiAlertTriangle}
                  color={color}
                  text={inc.summary?.slice(0, 80) || `Incident ${inc.incident_id}`}
                  time={`<span className="badge ${badge}" style={{ fontSize: '0.6rem', padding: '0.1rem 0.4rem' }}>${severity}</span> · ${inc.created_at ? formatDate(inc.created_at) : 'Recently'}`}
                />
              );
            })}

            {!ghStatus?.latest_commit && recentAnalyses.length === 0 && recentIncidents.length === 0 && (
              <div className="empty-state" style={{ padding: '1.5rem' }}>
                <h3>No recent activity</h3>
                <p>Activity will appear here as events are processed</p>
              </div>
            )}
          </div>
        </div>
      </div>

      {projects.length > 0 && (
        <div className="glass-panel">
          <div className="flex-between" style={{ marginBottom: '1rem' }}>
            <div className="card-header" style={{ margin: 0 }}>
              <FiBox size={16} />
              <h3>Connected Repositories</h3>
            </div>
            <button className="btn btn-ghost btn-sm" onClick={() => navigate('/repositories')}>
              View All
            </button>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
            {projects.slice(0, 6).map(p => (
              <RepoListItem key={p.id} p={p} onClick={() => navigate(`/repositories/${p.id}`)} />
            ))}
          </div>
        </div>
      )}

      {!ghStatus?.connected && (
        <div className="glass-panel" style={{ marginTop: '1.25rem', textAlign: 'center', padding: '2.5rem', border: '1px solid rgba(59, 130, 246, 0.15)' }}>
          <FiGithub size={32} style={{ color: 'var(--text-muted)', marginBottom: '0.75rem' }} />
          <h3 style={{ fontSize: '1rem', marginBottom: '0.5rem' }}>Connect Your GitHub Account</h3>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: '1rem', maxWidth: '400px', margin: '0 auto 1rem' }}>
            Connect your GitHub account to start managing repositories, enable CI/CD monitoring, and unlock AI-powered incident analysis.
          </p>
          <button className="btn btn-primary" onClick={() => navigate('/github')}>
            <FiGithub size={16} /> Connect GitHub
          </button>
        </div>
      )}
    </div>
  );
}
