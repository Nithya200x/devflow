import api from './api';

// Normalize a single GitHub repo payload so downstream components never read
// undefined owner/full_name/name or non-numeric stars/forks. Missing fields
// are coalesced into safe defaults rather than crashing the UI.
const normalizeRepo = (r) => {
  if (!r || typeof r !== 'object') return null;
  const owner = typeof r.owner === 'string' ? r.owner : (r.owner?.login || '');
  const name = typeof r.name === 'string' ? r.name : '';
  const fullName = typeof r.full_name === 'string' && r.full_name
    ? r.full_name
    : (owner && name ? `${owner}/${name}` : '');
  const num = (v) => (Number.isFinite(Number(v)) && v != null ? Number(v) : 0);
  return {
    ...r,
    id: r.id ?? r.repo_id ?? null,
    repo_id: r.repo_id ?? r.id ?? null,
    owner,
    name,
    full_name: fullName,
    description: r.description ?? '',
    html_url: r.html_url ?? '',
    language: r.language ?? '',
    stars: num(r.stars ?? r.stargazers_count),
    forks: num(r.forks ?? r.forks_count),
    visibility: r.visibility ?? (r.private ? 'private' : 'public'),
  };
};

const normalizeRepoList = (data) => (Array.isArray(data) ? data.map(normalizeRepo).filter(Boolean) : []);

export const getGitHubStatus = async () => {
  const res = await api.get('/github/status');
  return res.data ?? { connected: false, github_username: '' };
};

export const connectGitHub = async (token) => {
  const res = await api.post('/github/connect', { token });
  return res.data;
};

export const disconnectGitHub = async () => {
  const res = await api.delete('/github/disconnect');
  return res.data;
};

export const getGitHubRepos = async () => normalizeRepoList((await api.get('/github/repos')).data);
export const getConnectedRepos = async () => normalizeRepoList((await api.get('/github/repositories')).data);

export const connectRepo = async (owner, name) => {
  const res = await api.post('/github/repositories', { owner, name });
  return res.data;
};

export const disconnectRepo = async (repoId) => {
  const res = await api.delete(`/github/repositories/${repoId}`);
  return res.data;
};

export const getRepoDetails = async (repoId) => {
  const res = await api.get(`/github/repositories/${repoId}/details`);
  return res.data;
};

export const getRepoCommits = async (repoId, branch) => {
  const params = branch ? `?branch=${branch}` : '';
  const res = await api.get(`/github/repositories/${repoId}/commits${params}`);
  return res.data;
};

export const getRepoBranches = async (repoId) => {
  const res = await api.get(`/github/repositories/${repoId}/branches`);
  return res.data;
};

export const getRepoPulls = async (repoId, state) => {
  const params = state ? `?state=${state}` : '';
  const res = await api.get(`/github/repositories/${repoId}/pulls${params}`);
  return res.data;
};

export const getRepoContributors = async (repoId) => {
  const res = await api.get(`/github/repositories/${repoId}/contributors`);
  return res.data;
};

export const getGitHubDashboard = async () => {
  const res = await api.get('/github/dashboard');
  return res.data;
};

export const testGitHubConnection = async (token) => {
  const res = await api.post('/github/test', { token });
  return res.data;
};
