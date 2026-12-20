import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { BrowserRouter } from 'react-router-dom';
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import api from '../services/api';
import Repositories from '../pages/Repositories/index.jsx';
import { ToastProvider } from '../components/Notifications/ToastContainer';

// Integration test: uses the REAL githubService (normalization) and the REAL
// Repositories component. Only the HTTP layer (api.get/api.post) is stubbed,
// so the full connect -> refresh -> list flow runs through the real service
// stack and proves the UI tolerates null/undefined GitHub fields (the
// production "Cannot read properties of undefined (reading 'toUpperCase')"
// crash). apiCache.test.js separately covers api.js caching/dedupe.

let availableRepos = [];
let connectedRepos = [];

const nullHeavyRepo = (over = {}) => ({
  id: 1, name: 'repo-a', full_name: undefined, owner: undefined,
  description: null, html_url: undefined, language: undefined, stars: undefined,
  forks: undefined, private: undefined, ...over,
});

const stubHttp = () => {
  vi.spyOn(api, 'get').mockImplementation(async (url) => {
    if (String(url).includes('/github/status')) return { data: { connected: false, github_username: '' } };
    if (String(url).includes('/github/repositories')) return { data: connectedRepos };
    if (String(url).includes('/github/repos')) return { data: availableRepos };
    return { data: [] };
  });
  vi.spyOn(api, 'post').mockImplementation(async (url) => {
    if (String(url).includes('/github/connect')) return { data: { github_username: 'octocat' } };
    return { data: {} };
  });
};

const renderRepo = () =>
  render(
    <BrowserRouter>
      <ToastProvider>
        <Repositories />
      </ToastProvider>
    </BrowserRouter>
  );

describe('Repositories integration (real githubService + component, stubbed HTTP)', () => {
  beforeEach(() => {
    availableRepos = [nullHeavyRepo()];
    connectedRepos = [];
    stubHttp();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders repos with null/undefined fields through the real service stack without throwing', async () => {
    availableRepos = [
      nullHeavyRepo({ id: 1, name: 'repo-null' }),
      { id: 2, name: 'repo-full', full_name: 'owner/full', owner: 'owner', stars: 5, forks: 1, language: 'JS' },
    ];
    renderRepo();
    await waitFor(() => expect(screen.getByText('repo-null')).toBeInTheDocument());
    expect(screen.getByText('repo-full')).toBeInTheDocument();
  });

  it('full Connect -> refresh -> list flow renders null-heavy repos without a JS exception', async () => {
    availableRepos = [nullHeavyRepo({ id: 10, name: 'after-connect' })];
    connectedRepos = [
      { repo_id: 10, id: 10, name: 'connected-null', full_name: null, owner: null, description: null, stars: null, forks: null },
    ];
    const user = userEvent.setup();
    renderRepo();
    await waitFor(() => expect(screen.getByLabelText('GitHub Personal Access Token')).toBeInTheDocument());
    await user.type(screen.getByLabelText('GitHub Personal Access Token'), 'ghp_integration');
    await user.click(screen.getByRole('button', { name: 'Connect GitHub' }));
    // After connect the page refreshes the list and renders the null-heavy repos
    await waitFor(() => expect(screen.getByText('after-connect')).toBeInTheDocument());
    expect(screen.getByText('connected-null')).toBeInTheDocument();
  });

  it('handles non-array/null repository payloads gracefully through the real services', async () => {
    availableRepos = null;
    connectedRepos = undefined;
    renderRepo();
    expect(await screen.findByText(/No Connected Repositories/i)).toBeInTheDocument();
  });
});