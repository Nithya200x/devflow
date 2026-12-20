import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import Login from '../pages/Login';
import * as authService from '../services/authService';
import { AuthContext } from '../contexts/auth-context';

vi.mock('../services/authService', () => ({
  login: vi.fn(),
  register: vi.fn(),
}));

describe('Login page', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  const renderLogin = () => {
    const saveAuth = vi.fn();
    render(
      <AuthContext.Provider value={{ user: {}, token: null, isAuthenticated: false, saveAuth, logout: vi.fn() }}>
        <MemoryRouter initialEntries={['/login']}>
          <Login />
        </MemoryRouter>
      </AuthContext.Provider>
    );
    return saveAuth;
  };

  const fillAndSubmitLogin = (username = 'alice', password = 'wrong') => {
    fireEvent.change(screen.getByPlaceholderText('Enter your username'), { target: { value: username } });
    fireEvent.change(screen.getByPlaceholderText('Enter your password'), { target: { value: password } });
    fireEvent.submit(screen.getByRole('button', { name: /sign in to console/i }).closest('form'));
  };

  it('submits credentials and calls saveAuth on success', async () => {
    const saveAuth = vi.fn();
    authService.login.mockResolvedValue({
      access_token: 'tok-123',
      user: { username: 'alice', role: 'developer' },
    });

    render(
      <AuthContext.Provider value={{ user: {}, token: null, isAuthenticated: false, saveAuth, logout: vi.fn() }}>
        <MemoryRouter initialEntries={['/login']}>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/" element={<div>Home Dashboard</div>} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    fireEvent.change(screen.getByPlaceholderText('Enter your username'), { target: { value: 'alice' } });
    fireEvent.change(screen.getByPlaceholderText('Enter your password'), { target: { value: 'secret123' } });
    fireEvent.submit(screen.getByRole('button', { name: /sign in to console/i }).closest('form'));

    await waitFor(() => {
      expect(authService.login).toHaveBeenCalledWith('alice', 'secret123');
      expect(saveAuth).toHaveBeenCalledWith('tok-123', { username: 'alice', role: 'developer' });
      expect(screen.getByText('Home Dashboard')).toBeInTheDocument();
    });
  });

  it('shows server error on 401 invalid credentials', async () => {
    authService.login.mockRejectedValue({ response: { status: 401, data: { msg: 'Invalid credentials' } } });

    render(
      <AuthContext.Provider value={{ user: {}, token: null, isAuthenticated: false, saveAuth: vi.fn(), logout: vi.fn() }}>
        <MemoryRouter initialEntries={['/login']}>
          <Login />
        </MemoryRouter>
      </AuthContext.Provider>
    );

    fireEvent.change(screen.getByPlaceholderText('Enter your username'), { target: { value: 'alice' } });
    fireEvent.change(screen.getByPlaceholderText('Enter your password'), { target: { value: 'wrong' } });
    fireEvent.submit(screen.getByRole('button', { name: /sign in to console/i }).closest('form'));

    expect(await screen.findByText('Invalid credentials')).toBeInTheDocument();
  });

  it('shows a cold-start/warming-up message (not "Cannot connect") when the login request times out', async () => {
    authService.login.mockRejectedValue({ code: 'ECONNABORTED', message: 'timeout of 60000ms exceeded' });
    renderLogin();
    fillAndSubmitLogin();
    expect(await screen.findByText(/warming up or taking longer than usual/i)).toBeInTheDocument();
    expect(screen.queryByText(/Cannot connect to server/i)).not.toBeInTheDocument();
  });

  it('shows "Cannot connect to server" for a genuine network error (no response, not a timeout)', async () => {
    authService.login.mockRejectedValue({ code: 'ERR_NETWORK', message: 'Network Error' });
    renderLogin();
    fillAndSubmitLogin();
    expect(await screen.findByText(/Cannot connect to server/i)).toBeInTheDocument();
  });

  it('shows a server error message on HTTP 500', async () => {
    authService.login.mockRejectedValue({ response: { status: 500, data: {} } });
    renderLogin();
    fillAndSubmitLogin();
    expect(await screen.findByText(/Server error\. Please try again in a moment\./)).toBeInTheDocument();
  });

  it('redirects away from /login if already authenticated', () => {
    render(
      <AuthContext.Provider value={{ user: { username: 'alice' }, token: 'valid', isAuthenticated: true, saveAuth: vi.fn(), logout: vi.fn() }}>
        <MemoryRouter initialEntries={['/login']}>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/" element={<div>Already Authed</div>} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    expect(screen.getByText('Already Authed')).toBeInTheDocument();
  });
});
