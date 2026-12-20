import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { FiSearch, FiGithub, FiStar, FiGitBranch, FiCode, FiCpu, FiExternalLink, FiPlus, FiCheckCircle, FiX, FiEye, FiEyeOff, FiLock, FiUnlock, FiRefreshCw } from 'react-icons/fi';
import * as githubService from '../../services/githubService';
import { invalidateCache } from '../../services/api';
import { ConfirmDialog } from '../../components/Common/ConfirmDialog';
import { useToast } from '../../components/Notifications/toastContext';
import { Breadcrumbs } from '../../components/Repository/Breadcrumbs';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { EmptyState } from '../../components/Common/EmptyState';

function SetupOverlay({ name, status, errorMsg }) {
  return (
    <div className="setup-overlay">
      <div className="setup-card">
        {status === 'connecting' && (
          <>
            <div className="setup-icon">
              <div className="animate-spin" style={{ width: 28, height: 28, border: '3px solid rgba(139,92,246,0.2)', borderTopColor: 'var(--accent-violet)', borderRadius: '50%' }} />
            </div>
            <h2>Connecting {name}</h2>
            <p>Setting up your DevFlow managed project</p>
          </>
        )}
        {status === 'success' && (
          <>
            <div className="setup-icon" style={{ background: 'rgba(16, 185, 129, 0.15)', color: '#34d399' }}>
              <FiCheckCircle size={28} />
            </div>
            <h2>Connected {name}</h2>
            <p>Redirecting to dashboard...</p>
          </>
        )}
        {status === 'failed' && (
          <>
            <div className="setup-icon" style={{ background: 'rgba(239, 68, 68, 0.15)', color: '#f87171' }}>
              <FiX size={28} />
            </div>
            <h2>Connection Failed</h2>
            <p>{errorMsg || 'An error occurred while connecting the repository'}</p>
          </>
        )}
      </div>
    </div>
  );
}

export default function Repositories() {
  const navigate = useNavigate();
  const toast = useToast();
  const [connected, setConnected] = useState([]);
  const [available, setAvailable] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState('');
  const [connecting, setConnecting] = useState(null);
  const [confirmDisconnectRepo, setConfirmDisconnectRepo] = useState(null);
  const [disconnecting, setDisconnecting] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  
  // GitHub PAT connection state
  const [githubStatus, setGithubStatus] = useState(null);
  const [githubToken, setGithubToken] = useState('');
  const [showToken, setShowToken] = useState(false);
  const [tokenAction, setTokenAction] = useState(null); // 'connecting', 'testing', 'disconnecting'
  const [tokenError, setTokenError] = useState(null);

  const loadGithubStatus = useCallback(async () => {
    try {
      const status = await githubService.getGitHubStatus();
      setGithubStatus(status);
    } catch (err) {
      console.warn('Failed to fetch GitHub status:', err);
      setGithubStatus({ connected: false, github_username: '' });
    }
  }, []);

  const loadData = useCallback(async (cancelled) => {
    try {
      setLoading(true);
      const [c, a] = await Promise.all([
        githubService.getConnectedRepos().catch(() => []),
        githubService.getGitHubRepos().catch(() => []),
      ]);
      if (cancelled?.()) return;
      setConnected(Array.isArray(c) ? c : []);
      setAvailable(Array.isArray(a) ? a : []);
      setError(null);
    } catch (err) {
      if (!cancelled?.()) setError(err);
    } finally {
      if (!cancelled?.()) setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    const loadInitial = async () => {
      await loadGithubStatus();
      if (!cancelled) {
        await loadData(() => cancelled);
      }
    };
    loadInitial();
    return () => { cancelled = true; };
  }, [loadData, loadGithubStatus, refreshKey]);

  const handleConnect = async (owner, name) => {
    const repoName = `${owner}/${name}`;
    setConnecting({ name: repoName, status: 'connecting' });
    try {
      const result = await githubService.connectRepo(owner, name);
      toast.success(`Connected ${repoName}`);
      invalidateCache('/github');
      if (result?.project_id) {
        setConnecting({ name: repoName, status: 'success' });
        setTimeout(() => {
          setConnecting(null);
          navigate(`/repositories/${result.project_id}`);
        }, 1000);
      } else {
        setConnecting(null);
        setRefreshKey(k => k + 1);
      }
    } catch (err) {
      const msg = err?.response?.data?.msg || err.message || 'Failed to connect repository';
      toast.error(msg);
      setConnecting({ name: repoName, status: 'failed', errorMsg: msg });
    }
  };

  const handleDisconnect = async () => {
    if (!confirmDisconnectRepo) return;
    setDisconnecting(true);
    try {
      await githubService.disconnectRepo(confirmDisconnectRepo.id);
      toast.success(`Disconnected ${confirmDisconnectRepo.name}`);
      invalidateCache('/github');
      setConfirmDisconnectRepo(null);
      setRefreshKey(k => k + 1);
    } catch (err) {
      toast.error(err?.response?.data?.msg || 'Failed to disconnect repository');
      setError(err);
    } finally {
      setDisconnecting(false);
    }
  };

  // GitHub PAT connection handlers
  const handleTestConnection = async () => {
    if (!githubToken.trim()) {
      setTokenError('Please enter a GitHub Personal Access Token');
      return;
    }
    setTokenAction('testing');
    setTokenError(null);
    try {
      const result = await githubService.testGitHubConnection(githubToken);
      toast.success(`Connection successful for @${result.github_username}`);
      setGithubToken('');
      setTokenError(null);
    } catch (err) {
      const msg = err?.response?.data?.msg || err.message || 'Connection test failed';
      setTokenError(msg);
      toast.error(msg);
    } finally {
      setTokenAction(null);
    }
  };

  const handleConnectGithub = async () => {
    if (!githubToken.trim()) {
      setTokenError('Please enter a GitHub Personal Access Token');
      return;
    }
    setTokenAction('connecting');
    setTokenError(null);
    try {
      const result = await githubService.connectGitHub(githubToken);
      toast.success(`GitHub connected as @${result.github_username}`);
      setGithubToken('');
      setGithubStatus({ connected: true, github_username: result.github_username });
      setTokenError(null);
      // Refresh repositories after connecting (bypass stale cache)
      invalidateCache('/github');
      setRefreshKey(k => k + 1);
    } catch (err) {
      const msg = err?.response?.data?.msg || err.message || 'Failed to connect GitHub';
      setTokenError(msg);
      toast.error(msg);
    } finally {
      setTokenAction(null);
    }
  };

  const handleDisconnectGithub = async () => {
    setTokenAction('disconnecting');
    setTokenError(null);
    try {
      await githubService.disconnectGitHub();
      toast.success('GitHub disconnected');
      setGithubStatus({ connected: false, github_username: '' });
      invalidateCache('/github');
      setRefreshKey(k => k + 1);
    } catch (err) {
      const msg = err?.response?.data?.msg || err.message || 'Failed to disconnect GitHub';
      setTokenError(msg);
      toast.error(msg);
    } finally {
      setTokenAction(null);
    }
  };

  const handleRefreshRepos = async () => {
    try {
      await githubService.getGitHubRepos();
      invalidateCache('/github');
      setRefreshKey(k => k + 1);
      toast.success('Repositories refreshed');
    } catch {
      toast.error('Failed to refresh repositories');
    }
  };

  const connectedIds = new Set(connected.map(r => r.repo_id));
  const filtered = available.filter(r =>
    r.full_name?.toLowerCase().includes(search.toLowerCase()) ||
    r.name?.toLowerCase().includes(search.toLowerCase())
  );

  if (loading) return <LoadingSpinner />;

  return (
    <div>
      {connecting && <SetupOverlay name={connecting.name} status={connecting.status} errorMsg={connecting.errorMsg} />}

      <Breadcrumbs items={[
        { label: 'Dashboard', path: '/' },
        { label: 'Repositories' },
      ]} />

      <div className="page-header" style={{ marginTop: '1rem' }}>
        <div>
          <h1 className="page-title">Repositories</h1>
          <p className="page-subtitle">Connect repositories to enable monitoring, CI/CD, and AI analysis.</p>
        </div>
      </div>

      {error && <NetworkError error={error} onRetry={() => setRefreshKey(k => k + 1)} />}

      {/* GitHub Connection Card */}
      <div className="glass-panel" style={{ marginBottom: '2rem', borderColor: githubStatus?.connected ? 'rgba(16, 185, 129, 0.3)' : 'rgba(139, 92, 246, 0.2)' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1.5rem', alignItems: 'flex-start' }}>
          <div style={{ flex: 1, minWidth: '280px' }}>
            <h3 style={{ margin: 0, fontSize: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <FiGithub size={18} style={{ color: githubStatus?.connected ? '#34d399' : 'var(--accent-violet)' }} />
              GitHub Connection
            </h3>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginTop: '0.25rem' }}>
              Connect your GitHub account to access repositories, commits, branches, pull requests, and CI/CD workflows.
            </p>
          </div>

          {githubStatus?.connected ? (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1rem', alignItems: 'center' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                {githubStatus.github_username && (
                  <a href={`https://github.com/${githubStatus.github_username}`} target="_blank" rel="noopener noreferrer" style={{ textDecoration: 'none', color: 'inherit' }}>
                    <img 
                      src={`https://github.com/${githubStatus.github_username}.png?size=32`} 
                      alt={githubStatus.github_username}
                      style={{ width: 32, height: 32, borderRadius: '50%', border: '2px solid var(--accent-violet)' }}
                    />
                    <span style={{ fontWeight: 600, fontSize: '0.9rem' }}>@{githubStatus.github_username}</span>
                  </a>
                )}
                <span className="badge connected" style={{ fontSize: '0.7rem' }}>
                  <FiCheckCircle size={10} /> Connected
                </span>
              </div>
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                <button className="btn btn-ghost btn-sm" onClick={handleRefreshRepos} disabled={tokenAction !== null}>
                  <FiRefreshCw size={14} className={tokenAction === 'testing' ? 'spin' : ''} /> Refresh Repos
                </button>
                <button className="btn btn-danger btn-sm" onClick={handleDisconnectGithub} disabled={tokenAction !== null}>
                  <FiUnlock size={14} /> Disconnect
                </button>
              </div>
            </div>
          ) : (
            <div style={{ flex: 1, minWidth: '320px', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center' }}>
                <div style={{ flex: 1, minWidth: '200px', position: 'relative' }}>
                  <label style={{ display: 'block', fontSize: '0.75rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>
                    Personal Access Token
                  </label>
                  <div style={{ position: 'relative' }}>
                    <input
                      type={showToken ? 'text' : 'password'}
                      placeholder="Enter your GitHub Personal Access Token"
                      value={githubToken}
                      onChange={e => { setGithubToken(e.target.value); setTokenError(null); }}
                      className="input"
                      style={{ paddingRight: '90px', fontFamily: 'var(--mono-font)', fontSize: '0.85rem' }}
                      disabled={tokenAction !== null}
                      aria-label="GitHub Personal Access Token"
                    />
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => setShowToken(!showToken)}
                      style={{ position: 'absolute', right: '45px', top: '50%', transform: 'translateY(-50%)', padding: '0.25rem 0.5rem', fontSize: '0.7rem' }}
                      disabled={tokenAction !== null}
                      aria-label={showToken ? 'Hide token' : 'Show token'}
                    >
                      {showToken ? <FiEyeOff size={14} /> : <FiEye size={14} />}
                    </button>
                  </div>
                  {tokenError && <p style={{ color: '#ef4444', fontSize: '0.7rem', marginTop: '0.25rem' }}>{tokenError}</p>}
                </div>
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                  <button className="btn btn-primary btn-sm" onClick={handleConnectGithub} disabled={tokenAction !== null || !githubToken.trim()}>
                    {tokenAction === 'connecting' ? (
                      <>
                        <span className="animate-spin" style={{ display: 'inline-block', width: 12, height: 12, border: '2px solid rgba(255,255,255,0.2)', borderTopColor: '#fff', borderRadius: '50%' }} />
                        Connecting...
                      </>
                    ) : (
                      <>
                        <FiLock size={14} /> Connect GitHub
                      </>
                    )}
                  </button>
                  <button className="btn btn-ghost btn-sm" onClick={handleTestConnection} disabled={tokenAction !== null || !githubToken.trim()}>
                    {tokenAction === 'testing' ? (
                      <>
                        <span className="animate-spin" style={{ display: 'inline-block', width: 12, height: 12, border: '2px solid rgba(255,255,255,0.2)', borderTopColor: '#fff', borderRadius: '50%' }} />
                        Testing...
                      </>
                    ) : (
                      <>
                        <FiCheckCircle size={14} /> Test Connection
                      </>
                    )}
                  </button>
                </div>
              </div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', lineHeight: '1.6', padding: '0.75rem', background: 'rgba(0,0,0,0.15)', borderRadius: '6px' }}>
                <strong>How to create a GitHub Personal Access Token:</strong>
                <ol style={{ margin: '0.5rem 0 0 1.2rem', padding: 0 }}>
                  <li>Go to <a href="https://github.com/settings/tokens" target="_blank" rel="noopener noreferrer" style={{ color: 'var(--accent-cyan)' }}>GitHub Settings → Developer settings → Personal access tokens</a></li>
                  <li>Choose <strong>Classic</strong> (<code>ghp_</code>) or <strong>Fine-grained</strong> (<code>github_pat_</code>) token</li>
                  <li>Select minimum scopes: <code>repo</code> (full control of private repos), <code>read:org</code>, <code>read:user</code>, <code>workflow</code> (for CI/CD)</li>
                  <li>Generate token, copy it, and paste it above</li>
                </ol>
                <p style={{ margin: '0.5rem 0 0 0', fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                  Supports both classic (<code>ghp_</code>) and fine-grained (<code>github_pat_</code>) tokens. Tokens are encrypted and never exposed.
                </p>
              </div>
            </div>
          )}
        </div>
      </div>

      {connected.length > 0 && (
        <div style={{ marginBottom: '2.5rem' }}>
          <h3 style={{ fontSize: '1rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiCpu size={16} style={{ color: 'var(--accent-violet)' }} />
            DevFlow Managed Projects ({connected.length})
          </h3>
          <div className="grid-cards">
            {connected.map(r => (
              <div key={r.id} className="glass-panel card-hover"
                onClick={() => r.project_id ? navigate(`/repositories/${r.project_id}`) : null}
                style={{ cursor: r.project_id ? 'pointer' : 'default' }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.75rem' }}>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <h3 style={{ margin: 0, fontSize: '1rem', color: '#fff', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{r.name}</h3>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.8rem', marginTop: '0.2rem' }}>
                      {r.full_name || `${r.github_owner || r.owner}/${r.name}`}
                    </p>
                  </div>
                  <span className="badge connected"><FiCpu size={10} /> Managed</span>
                </div>

                <p style={{ color: 'var(--text-secondary)', fontSize: '0.8rem', flex: 1, marginBottom: '1rem', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                  {r.description || 'Connected project with full monitoring enabled'}
                </p>

                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div style={{ display: 'flex', gap: '1rem', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                    {r.language && <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}><FiCode size={14} /> {r.language}</span>}
                    <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}><FiStar size={14} /> {r.stars || 0}</span>
                  </div>
                  <div style={{ display: 'flex', gap: '0.4rem' }}>
                    <button className="btn btn-ghost btn-sm" onClick={e => { e.stopPropagation(); navigate(`/github/repos/${r.id}`); }}>
                      Details
                    </button>
                    <button className="btn btn-danger btn-sm" onClick={e => { e.stopPropagation(); setConfirmDisconnectRepo(r); }}>
                      Disconnect
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {connected.length === 0 && (
        <div className="glass-panel" style={{ textAlign: 'center', padding: '2.5rem', marginBottom: '2.5rem', borderColor: 'rgba(139, 92, 246, 0.08)' }}>
          <FiCpu size={36} style={{ color: 'var(--text-muted)', marginBottom: '0.75rem' }} />
          <h3 style={{ fontSize: '1rem', marginBottom: '0.5rem' }}>No Connected Repositories</h3>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', maxWidth: '360px', margin: '0 auto 1rem' }}>
            Connect a GitHub repository to enable CI/CD monitoring, Kubernetes tracking, incident detection, and AI root cause analysis.
          </p>
          <button className="btn btn-primary" onClick={() => navigate('/github')}>
            <FiGithub size={16} /> Connect GitHub Account
          </button>
        </div>
      )}

      <div style={{ marginBottom: '1.5rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
          <h3 style={{ fontSize: '1rem', margin: 0 }}>
            GitHub Repositories ({filtered.length})
          </h3>
          <button className="btn btn-ghost btn-sm" onClick={() => setRefreshKey(k => k + 1)}>
            Refresh
          </button>
        </div>
        <div className="input-group" style={{ maxWidth: '400px', margin: 0 }}>
          <div style={{ position: 'relative' }}>
            <FiSearch style={{ position: 'absolute', left: '1rem', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
            <input
              type="text"
              placeholder="Search repositories..."
              value={search}
              onChange={e => setSearch(e.target.value)}
              style={{ paddingLeft: '2.75rem' }}
            />
          </div>
        </div>
      </div>

      {filtered.length === 0 ? (
        <EmptyState message="No repositories found" icon={FiGithub} />
      ) : (
        <div className="grid-cards">
          {filtered.map(r => {
            const isConnected = connectedIds.has(r.id);
            return (
              <div key={r.id} className={`glass-panel card-hover${isConnected ? ' repo-card-connected' : ''}`}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.75rem' }}>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <h3 style={{ margin: 0, fontSize: '1rem', color: '#fff', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {r.name}
                      {isConnected && <span className="badge connected" style={{ marginLeft: '0.5rem', fontSize: '0.6rem' }}><FiCpu size={10} /> Managed</span>}
                    </h3>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.8rem', marginTop: '0.2rem' }}>
                      {r.owner || r.full_name?.split('/')[0]}
                    </p>
                  </div>
                  <span className={`badge ${r.visibility === 'private' || r.private ? 'neutral' : 'success'}`}>
                    {r.visibility === 'private' || r.private ? 'Private' : 'Public'}
                  </span>
                </div>

                <p style={{ color: 'var(--text-secondary)', fontSize: '0.8rem', marginBottom: '1rem', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                  {r.description || 'No description'}
                </p>

                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div style={{ display: 'flex', gap: '1rem', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                    {r.language && <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}><FiCode size={14} /> {r.language}</span>}
                    <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}><FiStar size={14} /> {r.stars || 0}</span>
                    {r.forks !== undefined && <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}><FiGitBranch size={14} /> {r.forks}</span>}
                  </div>
                  <div style={{ display: 'flex', gap: '0.4rem' }} onClick={e => e.stopPropagation()}>
                    <button className="btn btn-ghost btn-sm"
                      onClick={() => window.open(r.html_url, '_blank', 'noopener,noreferrer')}>
                      <FiExternalLink size={12} />
                    </button>
                    {isConnected && (() => {
                      const match = connected.find(c => c.repo_id === r.id);
                      return (
                        <button className="btn btn-ghost btn-sm"
                          onClick={() => match && navigate(`/github/repos/${match.id}`)}>
                          Details
                        </button>
                      );
                    })()}
                    {isConnected ? (
                      <button className="btn btn-primary btn-sm" onClick={() => {
                    const match = connected.find(c => c.repo_id === r.id);
                    if (match?.project_id) navigate(`/repositories/${match.project_id}`);
                  }}>
                        <FiCpu size={12} /> Open
                      </button>
                    ) : (
                      <button className="btn btn-primary btn-sm"
                        onClick={() => handleConnect(r.owner || r.full_name?.split('/')[0], r.name)}
                        disabled={connecting !== null}>
                        {connecting?.name === `${r.owner || r.full_name?.split('/')[0]}/${r.name}` && connecting?.status === 'connecting' ? (
                          <><span className="animate-spin" style={{ display: 'inline-block', width: 12, height: 12, border: '2px solid rgba(255,255,255,0.2)', borderTopColor: '#fff', borderRadius: '50%' }} /> Syncing</>
                        ) : (
                          <><FiPlus size={12} /> Connect</>
                        )}
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <ConfirmDialog
        open={Boolean(confirmDisconnectRepo)}
        title="Disconnect Repository"
        message={`Disconnect "${confirmDisconnectRepo?.name}" from DevFlow?`}
        confirmLabel="Disconnect"
        variant="danger"
        loading={disconnecting}
        onConfirm={handleDisconnect}
        onCancel={() => setConfirmDisconnectRepo(null)}
      />
    </div>
  );
}