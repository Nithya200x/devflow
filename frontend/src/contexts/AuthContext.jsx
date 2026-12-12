import { createContext, useState, useCallback, useEffect } from 'react';
import {
  clearAuthStorage,
  getTokenFromStorage,
  getUserFromStorage,
  isTokenExpired,
} from '../utils/helpers';

export const AuthContext = createContext(null);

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
    localStorage.setItem('token', accessToken);
    localStorage.setItem('user', JSON.stringify(userData));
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
