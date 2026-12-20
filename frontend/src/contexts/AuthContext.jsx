import { useState, useCallback, useEffect } from 'react';
import { AuthContext } from './auth-context';
import {
  clearAuthStorage,
  getTokenFromStorage,
  getUserFromStorage,
  isTokenExpired,
} from '../utils/helpers';
import { AuthRequestError, AUTH_STORAGE_ERROR } from '../utils/authErrors';

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => {
    const stored = getTokenFromStorage();
    if (stored && isTokenExpired(stored)) {
      clearAuthStorage();
      return null;
    }
    return stored;
  });
  const [user, setUser] = useState(getUserFromStorage);
  const isAuthenticated = !!token && !isTokenExpired(token);

  const saveAuth = useCallback((accessToken, userData) => {
    try {
      localStorage.setItem('token', accessToken);
      localStorage.setItem('user', JSON.stringify(userData));
    } catch {
      throw new AuthRequestError(AUTH_STORAGE_ERROR, 'Unable to save the session in this browser.');
    }
    setToken(accessToken);
    setUser(userData);
  }, []);

  const logout = useCallback(() => {
    clearAuthStorage();
    setToken(null);
    setUser({});
  }, []);

  // Auto-logout when the JWT expires while the app is open.
  useEffect(() => {
    if (!token) return undefined;
    const check = () => {
      if (isTokenExpired(token)) logout();
    };
    const interval = setInterval(check, 60000);
    check();
    return () => clearInterval(interval);
  }, [token, logout]);

  return (
    <AuthContext.Provider value={{ user, token, isAuthenticated, saveAuth, logout }}>
      {children}
    </AuthContext.Provider>
  );
}
