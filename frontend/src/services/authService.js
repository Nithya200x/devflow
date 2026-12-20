import api from './api';
import { AuthRequestError, INVALID_AUTH_RESPONSE } from '../utils/authErrors';

const AUTH_TIMEOUT_MS = 60000;

const isValidAuthResponse = (data) =>
  !!data &&
  typeof data === 'object' &&
  typeof data.access_token === 'string' &&
  data.access_token.length > 0 &&
  !!data.user &&
  typeof data.user === 'object';

const assertAuthResponse = (data) => {
  if (!isValidAuthResponse(data)) {
    throw new AuthRequestError(INVALID_AUTH_RESPONSE, 'The server returned an unexpected authentication response.');
  }
  return data;
};

export const login = async (username, password) => {
  const res = await api.post('/auth/login', { username, password }, { timeout: AUTH_TIMEOUT_MS });
  return assertAuthResponse(res.data);
};

export const register = async ({ name, email, username, password }) => {
  const res = await api.post('/auth/register', { name, email, username, password }, { timeout: AUTH_TIMEOUT_MS });
  return assertAuthResponse(res.data);
};