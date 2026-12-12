export const formatDate = (dateStr) => {
  if (!dateStr) return '';
  const d = new Date(dateStr);
  return d.toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' });
};

export const formatDateShort = (dateStr) => {
  if (!dateStr) return '';
  const d = new Date(dateStr);
  return d.toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' });
};

export const formatTime = (dateStr) => {
  if (!dateStr) return '';
  const d = new Date(dateStr);
  return d.toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata' });
};

export const getInitials = (username) => {
  return username ? username.charAt(0).toUpperCase() : 'U';
};

export const getUserFromStorage = () => {
  try {
    const user = localStorage.getItem('user');
    return user ? JSON.parse(user) : {};
  } catch {
    return {};
  }
};

export const getTokenFromStorage = () => {
  return localStorage.getItem('token');
};

export const decodeToken = (token) => {
  if (!token) return null;
  try {
    const payload = token.split('.')[1];
    if (!payload) return null;
    const base64 = payload.replace(/-/g, '+').replace(/_/g, '/');
    return JSON.parse(atob(base64));
  } catch {
    return null;
  }
};

export const isTokenExpired = (token, skewSeconds = 30) => {
  const payload = decodeToken(token);
  if (!payload || !payload.exp) return false; // no exp claim -> rely on server 401 handling
  return payload.exp * 1000 <= Date.now() + skewSeconds * 1000;
};

export const clearAuthStorage = () => {
  localStorage.removeItem('token');
  localStorage.removeItem('user');
};
