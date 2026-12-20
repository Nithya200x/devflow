import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { BrowserRouter } from 'react-router-dom';
import { vi, describe, it, expect, beforeEach } from 'vitest';
import Repositories from '../pages/Repositories/index.jsx';
import * as githubService from '../services/githubService';
import { ToastProvider } from '../components/Notifications/ToastContainer';

vi.mock('../services/githubService');
vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, invalidateCache: vi.fn() };
});
import { invalidateCache } from '../services/api';

const renderRepo = () =>
  render(
    <BrowserRouter>
      <ToastProvider>
        <Repositories />
      </ToastProvider>
    </BrowserRouter>
  );

const availableRepo = (over = {}) => ({
  id: 1, name: 'repo-a', full_name: 'owner-a/repo-a', owner: 'owner-a',
  description: 'desc', html_url: 'https://github.com/owner-a/repo-a',
  visibility: 'public', language: 'JavaScript', stars: 10, forks: 2, private: false, ...over,
});

describe('Repositories page data-contract robustness', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    githubService.getGitHubStatus.mockResolvedValue({ connected: false, github_username: '' });
    githubService.getConnectedRepos.mockResolvedValue([]);
    githubService.getGitHubRepos.mockResolvedValue([]);
    invalidateCache.mockClear();
  });

  it('renders with normal repos without throwing', async () => {
    githubService.getGitHubRepos.mockResolvedValue([availableRepo()]);
    githubService.getConnectedRepos.mockResolvedValue([]);
    renderRepo();
    await waitFor(() => expect(screen.getByText('repo-a')).toBeInTheDocument());
    expect(screen.getByText('owner-a')).toBeInTheDocument();
  });

  it('handles null/undefined owner and missing full_name on available repos (no .toUpperCase throw)', async () => {
    githubService.getGitHubRepos.mockResolvedValue([
      availableRepo({ id: 2, name: 'repo-b', full_name: undefined, owner: undefined, description: null, language: undefined, stars: undefined, forks: undefined }),
      availableRepo({ id: 3, name: 'repo-c', full_name: 'owner-c/repo-c', owner: 'owner-c', visibility: 'private' }),
    ]);
    githubService.getConnectedRepos.mockResolvedValue([]);
    renderRepo();
    await waitFor(() => expect(screen.getByText('repo-b')).toBeInTheDocument());
    expect(screen.getByText('repo-c')).toBeInTheDocument();
  });

  it('handles connected repos with null metadata without throwing', async () => {
    githubService.getGitHubRepos.mockResolvedValue([]);
    githubService.getConnectedRepos.mockResolvedValue([
      { id: 200, repo_id: 2, project_id: null, owner: null, name: 'repo-d', full_name: null, description: null, html_url: null, visibility: null, language: null, stars: null, forks: null },
    ]);
    renderRepo();
    await waitFor(() => expect(screen.getByText('repo-d')).toBeInTheDocument());
  });

  it('handles non-array/undefined service responses gracefully', async () => {
    githubService.getGitHubRepos.mockResolvedValue(null);
    githubService.getConnectedRepos.mockResolvedValue(undefined);
    renderRepo();
    await waitFor(() => expect(screen.getByText(/No Connected Repositories/i)).toBeInTheDocument());
  });

  it('renders token as password input and hides it by default', async () => {
    renderRepo();
    await waitFor(() => expect(screen.getByLabelText('GitHub Personal Access Token')).toBeInTheDocument());
    expect(screen.getByLabelText('GitHub Personal Access Token')).toHaveAttribute('type', 'password');
  });

  it('Test Connection works independently and does not persist the token', async () => {
    githubService.testGitHubConnection.mockResolvedValue({ github_username: 'octocat', login: 'octocat' });
    const user = userEvent.setup();
    renderRepo();
    await waitFor(() => expect(screen.getByLabelText('GitHub Personal Access Token')).toBeInTheDocument());
    const tokenInput = screen.getByLabelText('GitHub Personal Access Token');
    await user.type(tokenInput, 'ghp_testtoken123');
    await user.click(screen.getByRole('button', { name: /Test Connection/i }));
    await waitFor(() => expect(githubService.testGitHubConnection).toHaveBeenCalledWith('ghp_testtoken123'));
    // Test Connection clears the token field and does not persist it
    await waitFor(() => expect(tokenInput).toHaveValue(''));
    expect(localStorage.getItem('token')).toBeNull();
    expect(localStorage.getItem('github_token')).toBeNull();
  });

  it('Connect GitHub clears the token input and invalidates the repo cache after success', async () => {
    githubService.connectGitHub.mockResolvedValue({ github_username: 'octocat' });
    const user = userEvent.setup();
    renderRepo();
    await waitFor(() => expect(screen.getByLabelText('GitHub Personal Access Token')).toBeInTheDocument());
    const tokenInput = screen.getByLabelText('GitHub Personal Access Token');
    await user.type(tokenInput, 'ghp_secretvalue');
    await user.click(screen.getByRole('button', { name: 'Connect GitHub' }));
    await waitFor(() => expect(githubService.connectGitHub).toHaveBeenCalledWith('ghp_secretvalue'));
    await waitFor(() => expect(invalidateCache).toHaveBeenCalledWith('/github'));
    // connected view shows the username (success) and token is not persisted
    await waitFor(() => expect(screen.getByText(/@octocat/)).toBeInTheDocument());
    expect(localStorage.getItem('token')).toBeNull();
    expect(localStorage.getItem('github_token')).toBeNull();
  });

  it('disables Connect/Test buttons while an action is in flight (duplicate prevention)', async () => {
    githubService.connectGitHub.mockImplementation(() => new Promise(() => {})); // never resolves
    const user = userEvent.setup();
    renderRepo();
    await waitFor(() => expect(screen.getByLabelText('GitHub Personal Access Token')).toBeInTheDocument());
    await user.type(screen.getByLabelText('GitHub Personal Access Token'), 'ghp_x');
    await user.click(screen.getByRole('button', { name: 'Connect GitHub' }));
    await waitFor(() => expect(screen.getByRole('button', { name: /Connecting\.\.\./i })).toBeDisabled());
    // Test button should also be disabled while connecting (single in-flight action)
    expect(screen.getByRole('button', { name: /Test Connection/i })).toBeDisabled();
  });

  it('shows a failure message when the token is invalid (no JS exception)', async () => {
    githubService.testGitHubConnection.mockRejectedValue({
      response: { data: { msg: 'GitHub token is invalid or expired' } },
    });
    const user = userEvent.setup();
    renderRepo();
    await waitFor(() => expect(screen.getByLabelText('GitHub Personal Access Token')).toBeInTheDocument());
    await user.type(screen.getByLabelText('GitHub Personal Access Token'), 'ghp_bad');
    await user.click(screen.getByRole('button', { name: /Test Connection/i }));
    // error shown inline and via toast (multiple matches expected) — no JS exception
    expect((await screen.findAllByText(/GitHub token is invalid or expired/i)).length).toBeGreaterThan(0);
  });
});