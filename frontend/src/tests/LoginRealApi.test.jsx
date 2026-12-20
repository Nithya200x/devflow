import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useNavigate } from 'react-router-dom';
import Login from '../pages/Login';
import { AuthProvider } from '../contexts/AuthContext';
import { useAuth } from '../hooks/useAuth';
import api from '../services/api';

const DashboardProbe = () => {
  const { user, token, logout } = useAuth();
  const navigate = useNavigate();
  return (
    <div>
      <h1>Dashboard</h1>
      <p>Name:{user.name}</p>
      <p>Username:{user.username}</p>
      <p>Token:{token || 'none'}</p>
      <button
        onClick={() => {
          logout();
          navigate('/login');
        }}
      >
        Logout
      </button>
    </div>
  );
};

const renderApp = (initialEntry = '/login') => render(
  <AuthProvider>
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/" element={<DashboardProbe />} />
      </Routes>
    </MemoryRouter>
  </AuthProvider>
);

const fillAndSubmit = (username, password) => {
  fireEvent.change(screen.getByPlaceholderText('Enter your username'), { target: { value: username } });
  fireEvent.change(screen.getByPlaceholderText('Enter your password'), { target: { value: password } });
  fireEvent.submit(screen.getByRole('button', { name: /sign in to console/i }).closest('form'));
};

const installCapturingAdapter = () => {
  const original = api.defaults.adapter;
  api.defaults.adapter = (config) => {
    if (config.method === 'post' && config.url === '/auth/login') {
      const body = JSON.parse(typeof config.data === 'string' ? config.data : config.data);
      const payload = body.username === 'bob'
        ? { access_token: 'token-bob', user: { id: 2, name: 'Bob', role: 'developer', username: 'bob' } }
        : { access_token: 'token-alice', user: { id: 1, name: 'Alice', role: 'developer', username: 'alice' } };
      return Promise.resolve({ data: payload, status: 200, statusText: 'OK', headers: {}, config });
    }
    return Promise.resolve({ data: { ok: true }, status: 200, statusText: 'OK', headers: {}, config });
  };
  return () => { api.defaults.adapter = original; };
};

describe('Login with the real Axios instance', () => {
  let restoreAdapter;

  beforeEach(() => {
    localStorage.clear();
    restoreAdapter = installCapturingAdapter();
  });

  afterEach(() => {
    cleanup();
    restoreAdapter();
    localStorage.clear();
  });

  it('logs in, persists the session, and navigates to the dashboard', async () => {
    renderApp();
    fillAndSubmit('alice', 'secret123');

    await waitFor(() => expect(screen.getByText('Name:Alice')).toBeInTheDocument());
    expect(screen.getByText('Username:alice')).toBeInTheDocument();
    expect(screen.getByText('Token:token-alice')).toBeInTheDocument();
    expect(localStorage.getItem('token')).toBe('token-alice');
    expect(JSON.parse(localStorage.getItem('user')).username).toBe('alice');
  });

  it('supports logout, another login, and a refresh-restored session', async () => {
    renderApp();
    fillAndSubmit('alice', 'secret123');
    await waitFor(() => expect(screen.getByText('Name:Alice')).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /logout/i }));
    await waitFor(() => expect(screen.getByText(/Welcome to DevFlow/i)).toBeInTheDocument());
    expect(localStorage.getItem('token')).toBeNull();
    expect(localStorage.getItem('user')).toBeNull();

    fillAndSubmit('bob', 'secret123');
    await waitFor(() => expect(screen.getByText('Name:Bob')).toBeInTheDocument());
    expect(localStorage.getItem('token')).toBe('token-bob');

    cleanup();
    renderApp('/login');
    await waitFor(() => expect(screen.getByText('Name:Bob')).toBeInTheDocument());
    expect(screen.getByText('Token:token-bob')).toBeInTheDocument();
  });
});