import axios from 'axios';
import config from '../config/config';
import { clearAuthStorage } from '../utils/helpers';

const api = axios.create({
  baseURL: config.API_URL,
  timeout: 30000,
});

// ---------------------------------------------------------------------------
// Request deduplication + response cache for non-sensitive GET requests
// ---------------------------------------------------------------------------

// In-flight requests keyed by "method:url" to prevent duplicate calls.
const pendingRequests = new Map();

// Response cache keyed by "method:url". Only GET requests are cached.
// Each entry: { data, timestamp, ttlMs }.
const responseCache = new Map();

const CACHE_TTL_MS = 30_000; // 30 seconds for non-sensitive data

const cacheKey = (method, url) => `${String(method || 'get').toUpperCase()}:${url}`;

// Clear cached GET responses matching a URL prefix. Used after mutating
// GitHub account/repository state so stale repository data is never served.
export const invalidateCache = (prefix = '') => {
  for (const key of responseCache.keys()) {
    if (key.startsWith(`GET:${prefix}`)) responseCache.delete(key);
  }
};

export const clearCache = () => {
  responseCache.clear();
};

const isCacheable = (method, url) => {
  if (method.toLowerCase() !== 'get') return false;
  // Never cache authentication or sensitive endpoints.
  const sensitive = ['/auth/login', '/auth/register', '/auth/'];
  return !sensitive.some((s) => url.includes(s));
};

api.interceptors.request.use((reqConfig) => {
  let token;
  try {
    token = localStorage.getItem('token');
  } catch {
    token = null;
  }
  if (token) {
    reqConfig.headers.Authorization = `Bearer ${token}`;
  }

  const method = reqConfig.method || 'get';
  const url = reqConfig.url || '';
  const key = cacheKey(method, url);

  // Return cached response if available and not expired.
  if (isCacheable(method, url)) {
    const cached = responseCache.get(key);
    if (cached && Date.now() - cached.timestamp < cached.ttlMs) {
      const cachedResponse = {
        data: cached.data,
        status: 200,
        statusText: 'OK',
        headers: {},
        config: reqConfig,
      };
      return Promise.resolve(cachedResponse);
    }
  }

  // Deduplicate in-flight requests.
  if (pendingRequests.has(key)) {
    return pendingRequests.get(key);
  }

  const promise = (async () => {
    try {
      return await axios.request(reqConfig);
    } finally {
      pendingRequests.delete(key);
    }
  })();

  pendingRequests.set(key, promise);
  return promise;
});

api.interceptors.response.use(
  (response) => {
    try {
      const config = response.config;
      if (config && isCacheable(config.method || 'get', config.url || '')) {
        responseCache.set(cacheKey(config.method || 'get', config.url || ''), {
          data: response.data,
          timestamp: Date.now(),
          ttlMs: CACHE_TTL_MS,
        });
      }
    } catch {
      return response;
    }
    return response;
  },
  (error) => {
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
  }
);

export default api;
