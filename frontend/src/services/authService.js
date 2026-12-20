import api from './api';

const AUTH_TIMEOUT_MS = 60000;

export const login = async (username, password) => {
  const res = await api.post('/auth/login', { username, password }, { timeout: AUTH_TIMEOUT_MS });
  return res.data;
};

export const register = async ({ name, email, username, password }) => {
  const res = await api.post('/auth/register', { name, email, username, password }, { timeout: AUTH_TIMEOUT_MS });
  return res.data;
};
