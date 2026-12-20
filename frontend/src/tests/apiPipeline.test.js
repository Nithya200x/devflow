import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import api, { clearCache, requestInterceptor } from '../services/api';

const header = (headers, name) => (headers.get ? headers.get(name) : headers[name]);

const responseFor = (config) => ({
  data: { ok: true, method: config.method, url: config.url },
  status: 200,
  statusText: 'OK',
  headers: {},
  config,
});

describe('api request pipeline with the real Axios instance', () => {
  let originalAdapter;
  let calls;

  beforeEach(() => {
    localStorage.clear();
    clearCache();
    originalAdapter = api.defaults.adapter;
    calls = [];
    api.defaults.adapter = (config) => {
      calls.push(config);
      return Promise.resolve(responseFor(config));
    };
  });

  afterEach(() => {
    api.defaults.adapter = originalAdapter;
  });

  it('sends login as POST with URL, data, timeout and auth headers intact', async () => {
    localStorage.setItem('token', 'tok-123');
    const res = await api.post('/auth/login', { username: 'alice', password: 'secret123' }, {
      timeout: 60000,
      headers: { 'X-Custom': 'yes' },
    });

    expect(res.status).toBe(200);
    expect(calls).toHaveLength(1);
    const cfg = calls[0];
    expect(cfg.method).toBe('post');
    expect(cfg.url).toBe('/auth/login');
    expect(typeof cfg.data === 'string' ? JSON.parse(cfg.data) : cfg.data).toEqual({ username: 'alice', password: 'secret123' });
    expect(cfg.timeout).toBe(60000);
    expect(header(cfg.headers, 'Authorization')).toBe('Bearer tok-123');
    expect(header(cfg.headers, 'X-Custom')).toBe('yes');
  });

  it('preserves GET, PUT, PATCH and DELETE through the adapter', async () => {
    const cases = [
      ['get', '/dashboard/summary', undefined],
      ['put', '/github/settings', { visibility: 'private' }],
      ['patch', '/github/repos/1', { name: 'renamed' }],
      ['delete', '/github/repos/1', undefined],
    ];

    for (const [method, url, data] of cases) {
      calls.length = 0;
      if (method === 'delete') {
        await api.request({ method, url, data });
      } else {
        await api[method](url, data);
      }
      expect(calls).toHaveLength(1);
      expect(calls[0].method).toBe(method);
      expect(calls[0].url).toBe(url);
      if (data) {
        expect(typeof calls[0].data === 'string' ? JSON.parse(calls[0].data) : calls[0].data).toEqual(data);
      }
    }
  });

  it('defaults a missing method to GET', async () => {
    calls.length = 0;
    await api.request({ url: '/no-method' });
    expect(calls).toHaveLength(1);
    expect(calls[0].method).toBe('get');
    expect(calls[0].url).toBe('/no-method');
  });

  it('rejects a missing URL with a clear diagnostic before calling the adapter', async () => {
    calls.length = 0;
    await expect(api.request({ method: 'get' })).rejects.toMatchObject({
      code: 'ERR_INVALID_REQUEST_CONFIG',
      message: expect.stringContaining('URL'),
    });
    expect(calls).toHaveLength(0);
  });

  it('rejects a non-string method and URL in the shared request interceptor', async () => {
    await expect(requestInterceptor({ url: '/x', method: 123, headers: {} })).rejects.toMatchObject({
      code: 'ERR_INVALID_REQUEST_CONFIG',
      message: expect.stringContaining('method'),
    });
    await expect(requestInterceptor({ url: 42, method: 'get', headers: {} })).rejects.toMatchObject({
      code: 'ERR_INVALID_REQUEST_CONFIG',
      message: expect.stringContaining('URL'),
    });
  });

  it('attaches the auth token only when one is stored', async () => {
    localStorage.removeItem('token');
    calls.length = 0;
    await api.get('/github/repos');
    expect(header(calls[0].headers, 'Authorization')).toBeUndefined();

    localStorage.setItem('token', 'tok-456');
    calls.length = 0;
    await api.get('/github/repos');
    expect(header(calls[0].headers, 'Authorization')).toBe('Bearer tok-456');
  });

  it('keeps dashboard and repository API requests functional', async () => {
    await api.get('/dashboard/summary');
    await api.get('/github/repos');
    await api.post('/github/connect', { repo: 'acme/app' });

    expect(calls.map((c) => [c.method, c.url])).toEqual([
      ['get', '/dashboard/summary'],
      ['get', '/github/repos'],
      ['post', '/github/connect'],
    ]);
    expect(typeof calls[2].data === 'string' ? JSON.parse(calls[2].data) : calls[2].data).toEqual({ repo: 'acme/app' });
  });
});