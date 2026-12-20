import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { BrowserRouter } from 'react-router-dom';
import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import api, { createRequestAdapter, clearCache } from '../services/api';
import Repositories from '../pages/Repositories/index.jsx';
import { ToastProvider } from '../components/Notifications/ToastContainer';

const jsonResponse = (config, data) => ({
  data,
  status: 200,
  statusText: 'OK',
  headers: { 'Content-Type': 'application/json' },
  config,
});

describe('Issue #1 GitHub connect -> refresh -> list through the real api.js pipeline', () => {
  const originalAdapter = api.defaults.adapter;
  let baseAdapter;
  let calls;
  let connectedRepos;
  let availableRepos;
  let resolveConnect = () => {};

  beforeEach(() => {
    localStorage.clear();
    clearCache();
    connectedRepos = [];
    availableRepos = [
      {
        id: 10,
        name: 'widgets',
        full_name: 'acme/widgets',
        owner: 'acme',
        description: '',
        html_url: 'https://github.com/acme/widgets',
        language: 'JS',
        stars: 3,
        forks: 1,
        private: false,
      },
    ];
    calls = [];

    baseAdapter = async (config) => {
      calls.push(config);
      const url = config.url;
      const method = (config.method || 'get').toLowerCase();

      if (method === 'get' && url === '/github/status') {
        return jsonResponse(config, { connected: true, github_username: 'octocat' });
      }
      if (method === 'get' && url === '/github/repositories') {
        return jsonResponse(config, connectedRepos);
      }
      if (method === 'get' && url === '/github/repos') {
        return jsonResponse(config, availableRepos);
      }
      if (method === 'post' && url === '/github/repositories') {
        const body = typeof config.data === 'string' ? JSON.parse(config.data) : config.data;
        const created = {
          id: 101,
          repo_id: 101,
          name: body.name,
          full_name: `${body.owner}/${body.name}`,
          owner: body.owner,
          description: '',
          html_url: `https://github.com/${body.owner}/${body.name}`,
          language: 'JS',
          stars: 0,
          forks: 0,
          private: false,
          project_id: null,
        };
        connectedRepos = [created];
        return new Promise((resolve) => {
          resolveConnect = () => resolve(jsonResponse(config, created));
        });
      }
      return jsonResponse(config, {});
    };

    api.defaults.adapter = createRequestAdapter(baseAdapter);
  });

  afterEach(() => {
    api.defaults.adapter = originalAdapter;
  });

  const renderRepo = () => render(
    <BrowserRouter>
      <ToastProvider>
        <Repositories />
      </ToastProvider>
    </BrowserRouter>
  );

  it('connects a repo, refreshes, and lists it under DevFlow Managed Projects', async () => {
    const user = userEvent.setup();
    renderRepo();

    await waitFor(() => expect(screen.getByText('widgets')).toBeInTheDocument());
    expect(screen.getByText(/No Connected Repositories/i)).toBeInTheDocument();

    const connectButtons = screen.getAllByRole('button', { name: 'Connect' });
    expect(connectButtons.length).toBeGreaterThan(0);
    await user.click(connectButtons[0]);

    expect(await screen.findByText(/Connecting acme\/widgets/i)).toBeInTheDocument();

    resolveConnect();
    await waitFor(() => expect(screen.getByText(/DevFlow Managed Projects \(1\)/i)).toBeInTheDocument());
    expect(screen.getAllByText('widgets').length).toBeGreaterThanOrEqual(2);

    const postIndex = calls.findIndex((c) => c.method === 'post' && c.url === '/github/repositories');
    expect(postIndex).toBeGreaterThanOrEqual(0);
    expect(calls[postIndex].method).toBe('post');
    expect(calls[postIndex].url).toBe('/github/repositories');
    expect(JSON.parse(calls[postIndex].data)).toEqual({ owner: 'acme', name: 'widgets' });

    const refreshGets = calls.slice(postIndex + 1)
      .filter((c) => c.method === 'get' && c.url === '/github/repositories');
    expect(refreshGets.length).toBeGreaterThan(0);
    expect(calls.slice(postIndex + 1).some((c) => c.method === 'get' && c.url === '/github/repos')).toBe(true);
  });
});