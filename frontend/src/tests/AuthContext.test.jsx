import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, act } from '@testing-library/react';
import { AuthProvider } from '../contexts/AuthContext';
import { AuthContext } from '../contexts/auth-context';
import { useContext } from 'react';

function makeJwt(expSecondsFromNow) {
  const header = btoa(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = btoa(JSON.stringify({ sub: 'alice', exp: Math.floor(Date.now() / 1000) + expSecondsFromNow }));
  return `${header}.${payload}.sig`;
}

function Probe() {
  const { isAuthenticated, token } = useContext(AuthContext);
  return (
    <div>
      <span data-testid="auth-state">{isAuthenticated ? 'authed' : 'anon'}</span>
      <span data-testid="token-state">{token || 'none'}</span>
    </div>
  );
}

describe('AuthContext expiry handling', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
    localStorage.clear();
  });

  it('clears an already-expired token on initial load', () => {
    localStorage.setItem('token', makeJwt(-120));
    localStorage.setItem('user', JSON.stringify({ username: 'alice' }));

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>
    );

    expect(screen.getByTestId('auth-state')).toHaveTextContent('anon');
    expect(screen.getByTestId('token-state')).toHaveTextContent('none');
    expect(localStorage.getItem('token')).toBeNull();
  });

  it('auto-logs out when an active token expires on interval tick', () => {
    localStorage.setItem('token', makeJwt(45));
    localStorage.setItem('user', JSON.stringify({ username: 'alice' }));

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>
    );

    expect(screen.getByTestId('auth-state')).toHaveTextContent('authed');

    act(() => {
      vi.advanceTimersByTime(60000);
    });

    expect(screen.getByTestId('auth-state')).toHaveTextContent('anon');
    expect(localStorage.getItem('token')).toBeNull();
  });
});
