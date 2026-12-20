import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import Login from '../pages/Login';
import { AuthProvider } from '../contexts/AuthContext';
import { useAuth } from '../hooks/useAuth';
import api from '../services/api';

vi.mock('../services/api', () => ({
  default: { post: vi.fn(), get: vi.fn() },
  invalidateCache: vi.fn(),
  clearCache: vi.fn(),
}));

const post = api.post;

const Dashboard = () => {
  const { user, token, isAuthenticated } = useAuth();
  return (
    <div>
      <h1>Dashboard</h1>
      <p>Name:{user.name}</p>
      <p>Role:{user.role}</p>
      <p>Token:{token || 'none'}</p>
      <p>Authenticated:{String(isAuthenticated)}</p>
    </div>
  );
};

const renderLogin = () => {
  render(
    <AuthProvider>
      <MemoryRouter initialEntries={['/login']}>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/" element={<Dashboard />} />
        </Routes>
      </MemoryRouter>
    </AuthProvider>
  );
};

const fillAndSubmit = (username = 'Barath0509', password = 'secret123') => {
  fireEvent.change(screen.getByPlaceholderText('Enter your username'), { target: { value: username } });
  fireEvent.change(screen.getByPlaceholderText('Enter your password'), { target: { value: password } });
  fireEvent.submit(screen.getByRole('button', { name: /sign in to console/i }).closest('form'));
};

const validResponse = {
  access_token: 'token-abc-123',
  user: { id: 3, name: 'Barath', role: 'developer', username: 'Barath0509' },
};

beforeEach(() => {
  localStorage.clear();
  post.mockReset();
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('Login full authentication flow', () => {
  it('logs in on HTTP 200 with access_token and user and navigates to the dashboard', async () => {
    post.mockResolvedValue({ data: validResponse });
    renderLogin();
    fillAndSubmit();

    await waitFor(() => expect(screen.getByText('Dashboard')).toBeInTheDocument());
    expect(post).toHaveBeenCalledWith('/auth/login', { username: 'Barath0509', password: 'secret123' }, { timeout: 60000 });
    expect(screen.queryByText(/Welcome to DevFlow/i)).not.toBeInTheDocument();
  });

  it('extracts the top-level access_token and user (not a nested data payload)', async () => {
    post.mockResolvedValue({ data: validResponse });
    renderLogin();
    fillAndSubmit();

    await waitFor(() => expect(screen.getByText('Dashboard')).toBeInTheDocument());
    expect(localStorage.getItem('token')).toBe('token-abc-123');
  });

  it('persists the token and user in localStorage after a successful login', async () => {
    post.mockResolvedValue({ data: validResponse });
    renderLogin();
    fillAndSubmit();

    await waitFor(() => expect(localStorage.getItem('token')).toBe('token-abc-123'));
    expect(JSON.parse(localStorage.getItem('user'))).toEqual(validResponse.user);
  });

  it('initializes the authenticated user state for the dashboard', async () => {
    post.mockResolvedValue({ data: validResponse });
    renderLogin();
    fillAndSubmit();

    await waitFor(() => expect(screen.getByText('Name:Barath')).toBeInTheDocument());
    expect(screen.getByText('Role:developer')).toBeInTheDocument();
    expect(screen.getByText('Token:token-abc-123')).toBeInTheDocument();
    expect(screen.getByText('Authenticated:true')).toBeInTheDocument();
  });

  it('navigates to the dashboard after a successful login', async () => {
    post.mockResolvedValue({ data: validResponse });
    renderLogin();
    fillAndSubmit();

    await waitFor(() => expect(screen.getByText('Dashboard')).toBeInTheDocument());
    expect(screen.queryByText(/Welcome to DevFlow/i)).not.toBeInTheDocument();
  });

  it('rejects a malformed 200 response without saving credentials or navigating', async () => {
    post.mockResolvedValue({ data: { user: validResponse.user } });
    renderLogin();
    fillAndSubmit();

    expect(await screen.findByText(/unexpected response/i)).toBeInTheDocument();
    expect(screen.queryByText(/Cannot connect to server/i)).not.toBeInTheDocument();
    expect(screen.getByText(/Welcome to DevFlow/i)).toBeInTheDocument();
    expect(localStorage.getItem('token')).toBeNull();
    expect(screen.queryByText('Dashboard')).not.toBeInTheDocument();
  });

  it('shows a storage-specific error when token persistence fails, not a connection error', async () => {
    post.mockResolvedValue({ data: validResponse });
    const setItem = vi.spyOn(Storage.prototype, 'setItem').mockImplementation((key) => {
      if (key === 'token') throw new DOMException('QuotaExceededError', 'QuotaExceededError');
    });
    renderLogin();
    fillAndSubmit();

    expect(await screen.findByText(/Could not save your session/i)).toBeInTheDocument();
    expect(screen.queryByText(/Cannot connect to server/i)).not.toBeInTheDocument();
    expect(screen.getByText(/Welcome to DevFlow/i)).toBeInTheDocument();
    expect(screen.queryByText('Dashboard')).not.toBeInTheDocument();
    setItem.mockRestore();
  });

  it('does not show a connection error for an axios/interceptor failure after the HTTP call', async () => {
    post.mockRejectedValue({ code: 'ERR_INTERCEPTOR', message: 'Interceptor failed' });
    renderLogin();
    fillAndSubmit();

    expect(await screen.findByText(/We could not sign you in/i)).toBeInTheDocument();
    expect(screen.queryByText(/Cannot connect to server/i)).not.toBeInTheDocument();
  });

  it('shows a genuine network error for ERR_NETWORK', async () => {
    post.mockRejectedValue({ code: 'ERR_NETWORK', message: 'Network Error' });
    renderLogin();
    fillAndSubmit();

    expect(await screen.findByText(/Cannot connect to server/i)).toBeInTheDocument();
  });

  it('shows the backend message for HTTP 401', async () => {
    post.mockRejectedValue({ response: { status: 401, data: { msg: 'Invalid credentials' } } });
    renderLogin();
    fillAndSubmit();

    expect(await screen.findByText('Invalid credentials')).toBeInTheDocument();
    expect(screen.queryByText(/Cannot connect to server/i)).not.toBeInTheDocument();
  });

  it('shows a server error for HTTP 500', async () => {
    post.mockRejectedValue({ response: { status: 500, data: {} } });
    renderLogin();
    fillAndSubmit();

    expect(await screen.findByText(/Server error\. Please try again in a moment\./)).toBeInTheDocument();
    expect(screen.queryByText(/Cannot connect to server/i)).not.toBeInTheDocument();
  });

  it('shows a warming-up message for a timeout, not a connection error', async () => {
    post.mockRejectedValue({ code: 'ECONNABORTED', message: 'timeout of 60000ms exceeded' });
    renderLogin();
    fillAndSubmit();

    expect(await screen.findByText(/warming up or taking longer than usual/i)).toBeInTheDocument();
    expect(screen.queryByText(/Cannot connect to server/i)).not.toBeInTheDocument();
  });
});