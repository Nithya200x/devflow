import { useState, useEffect, useCallback } from 'react';
import { useParams } from 'react-router-dom';
import { FiGitCommit, FiGitBranch, FiCopy } from 'react-icons/fi';
import * as githubService from '../../services/githubService';
import { formatDate } from '../../utils/helpers';
import { useToast } from '../../components/Notifications/toastContext';
import { Breadcrumbs } from '../../components/Repository/Breadcrumbs';
import { RepositoryTabs } from '../../components/Repository/RepositoryTabs';
import { DataTable } from '../../components/Tables/DataTable';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { EmptyState } from '../../components/Common/EmptyState';

export default function Commits() {
  const { repoId } = useParams();
  const toast = useToast();
  const [commits, setCommits] = useState([]);
  const [branches, setBranches] = useState([]);
  const [selectedBranch, setSelectedBranch] = useState('');
  const [repo, setRepo] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      githubService.getRepoDetails(repoId).catch(() => null),
      githubService.getRepoBranches(repoId).catch(() => []),
    ]).then(([repoData, branchList]) => {
      if (cancelled) return;
      setRepo(repoData);
      setBranches(Array.isArray(branchList) ? branchList : []);
    });
    return () => { cancelled = true; };
  }, [repoId]);

  const fetchCommits = useCallback(async () => {
    try {
      setLoading(true);
      const data = await githubService.getRepoCommits(repoId, selectedBranch || undefined);
      setCommits(Array.isArray(data) ? data : []);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [repoId, selectedBranch]);

  useEffect(() => { (async () => { await fetchCommits(); })(); }, [fetchCommits]);

  const columns = [
    {
      key: 'sha',
      label: 'Commit',
      render: (c) => (
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          <FiGitCommit size={14} style={{ color: 'var(--accent-color)', flexShrink: 0 }} />
          <code style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            {c.sha ? c.sha.slice(0, 7) : '—'}
          </code>
          {c.sha && (
            <button
              className="btn btn-ghost btn-sm"
              style={{ padding: '0.15rem 0.35rem', fontSize: '0.7rem' }}
              onClick={() => { navigator.clipboard?.writeText(c.sha); toast.info('Commit SHA copied'); }}
              title="Copy full SHA"
            >
              <FiCopy size={12} />
            </button>
          )}
        </div>
      ),
    },
    {
      key: 'message',
      label: 'Message',
      render: (c) => <span style={{ fontWeight: 600, color: '#fff' }}>{c.message}</span>,
    },
    {
      key: 'author_name',
      label: 'Author',
      style: { color: 'var(--text-secondary)' },
      render: (c) => c.author_name || '—',
    },
    {
      key: 'date',
      label: 'Date',
      style: { color: 'var(--text-secondary)', whiteSpace: 'nowrap' },
      render: (c) => (c.date ? formatDate(c.date) : '—'),
    },
  ];

  if (loading) return <LoadingSpinner />;
  if (error) return <NetworkError error={error} onRetry={fetchCommits} />;

  return (
    <div>
      <Breadcrumbs items={[
        { label: 'Dashboard', path: '/' },
        { label: 'GitHub', path: '/github' },
        { label: 'Repositories', path: '/github/repos' },
        { label: repo?.name || 'Repository', path: `/github/repos/${repoId}` },
        { label: 'Commits' },
      ]} />

      <div className="page-header" style={{ marginTop: '1rem' }}>
        <div>
          <h1 className="page-title">Commits</h1>
          <p className="page-subtitle">Recent commit history</p>
        </div>
        {branches.length > 0 && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FiGitBranch size={15} style={{ color: 'var(--text-secondary)' }} />
            <select
              aria-label="Filter commits by branch"
              value={selectedBranch}
              onChange={(e) => setSelectedBranch(e.target.value)}
              style={{ fontSize: '0.85rem', padding: '0.4rem 0.75rem' }}
            >
              <option value="">Default Branch ({repo?.default_branch || 'main'})</option>
              {branches.map((b) => (
                <option key={b.name} value={b.name}>{b.name}</option>
              ))}
            </select>
          </div>
        )}
      </div>

      <RepositoryTabs repoId={repoId} />

      <div style={{ marginTop: '1.5rem' }}>
        {commits.length === 0 ? (
          <EmptyState message="No commits found" />
        ) : (
          <DataTable
            columns={columns}
            data={commits}
            searchPlaceholder="Search commits by message, author, or SHA..."
          />
        )}
      </div>
    </div>
  );
}
