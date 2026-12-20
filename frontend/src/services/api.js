import axios, { AxiosError } from 'axios';
import config from '../config/config';
import { clearAuthStorage } from '../utils/helpers';

const CACHE_TTL_MS = 30_000;

const pendingRequests = new Map();
const responseCache = new Map();

export const invalidateCache = (prefix = '') => {
  for (const key of responseCache.keys()) {
    if (key.startsWith(`GET:${prefix}`)) responseCache.delete(key);
  }
};

export const clearCache = () => {
  responseCache.clear();
};

const cacheKey = (method, url) => `${String(method || 'get').toUpperCase()}:${url}`;

const isCacheable = (method, url) => {
  if (method.toLowerCase() !== 'get') return false;
  const sensitive = ['/auth/login', '/auth/register', '/auth/'];
  return !sensitive.some((s) => url.includes(s));
};

const invalidConfig = (message, config) => new AxiosError(message, 'ERR_INVALID_REQUEST_CONFIG', undefined, config);

export const validateRequestConfig = (config) => {
  if (!config || typeof config !== 'object') {
    return invalidConfig('Invalid request configuration: expected an object', config);
  }
  if (config.method === undefined || config.method === null || config.method === '') {
    config.method = 'get';
  }
  if (typeof config.method !== 'string') {
    return invalidConfig('Invalid request method: expected a non-empty string', config);
  }
  if (typeof config.url !== 'string') {
    return invalidConfig('Invalid request URL: expected a string', config);
  }
  if (!config.headers || typeof config.headers !== 'object') {
    return invalidConfig('Invalid request headers: expected an object', config);
  }
  return config;
};

export const requestInterceptor = (reqConfig) => {
  const validated = validateRequestConfig(reqConfig);
  if (validated instanceof Error) return Promise.reject(validated);

  let token;
  try {
    token = localStorage.getItem('token');
  } catch {
    token = null;
  }
  if (token) {
    validated.headers.Authorization = `Bearer ${token}`;
  }
  return validated;
};

export const responseInterceptor = (response) => {
  try {
    const config = response.config;
    if (config && isCacheable(String(config.method || 'get').toLowerCase(), String(config.url || ''))) {
      responseCache.set(cacheKey(config.method, config.url), {
        data: response.data,
        timestamp: Date.now(),
        ttlMs: CACHE_TTL_MS,
      });
    }
  } catch {
    return response;
  }
  return response;
};

export const responseErrorInterceptor = (error) => {
  if (error.response && error.response.status === 401) {
    const data = error.response.data;
    const errorCode = data?.error_code;
    if (errorCode === 'GITHUB_TOKEN_INVALID') {
      return Promise.reject(error);
    }
    clearAuthStorage();
    try {
      window.location.href = '/login';
    } catch {
      return Promise.reject(error);
    }
  }
  return Promise.reject(error);
};

export const createRequestAdapter = (baseAdapter) => (reqConfig) => {
  const method = String(reqConfig.method || 'get').toLowerCase();
  const url = String(reqConfig.url || '');
  const key = cacheKey(method, url);

  if (isCacheable(method, url)) {
    const cached = responseCache.get(key);
    if (cached && Date.now() - cached.timestamp < cached.ttlMs) {
      reqConfig.transformResponse = [];
      return Promise.resolve({
        data: cached.data,
        status: 200,
        statusText: 'OK',
        headers: {},
        config: reqConfig,
      });
    }
  }

  if (pendingRequests.has(key)) {
    return pendingRequests.get(key);
  }

  const promise = baseAdapter(reqConfig).finally(() => {
    pendingRequests.delete(key);
  });
  pendingRequests.set(key, promise);
  return promise;
};

export const registerInterceptors = (instance) => {
  instance.interceptors.request.use(requestInterceptor, undefined, { synchronous: false });
  instance.interceptors.response.use(responseInterceptor, responseErrorInterceptor);
  return instance;
};

const api = axios.create({
  baseURL: config.API_URL,
  timeout: 30000,
});

const baseAdapter = axios.getAdapter(api.defaults.adapter);
api.defaults.adapter = createRequestAdapter(baseAdapter);
registerInterceptors(api);

export default api;