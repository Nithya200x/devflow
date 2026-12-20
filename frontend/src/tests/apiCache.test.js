import { describe, it, expect, beforeEach } from 'vitest';
import axios from 'axios';
import {
  createRequestAdapter,
  requestInterceptor,
  registerInterceptors,
  clearCache,
  invalidateCache,
} from '../services/api';

const responseFor = (data, config) => ({ data, status: 200, statusText: 'OK', headers: {}, config });

const header = (headers, name) => (headers.get ? headers.get(name) : headers[name]);

const makeClient = (base) => {
  const instance = axios.create({ baseURL: 'http://localhost:5000/api/v1', timeout: 30000 });
  instance.defaults.adapter = createRequestAdapter(base);
  registerInterceptors(instance);
  return instance;
};

const createBase = (handler) => {
  const calls = [];
  const base = (config) => {
    calls.push(config);
    return Promise.resolve(handler(config));
  };
  base.calls = calls;
  return base;
};

describe('api request adapter cache/dedupe/validation', () => {
  beforeEach(() => {
    localStorage.clear();
    clearCache();
  });

  it('serves a repeated GET from cache without another base call', async () => {
    const base = createBase((config) => responseFor({ repos: [config.url] }, config));
    const client = makeClient(base);

    const first = await client.get('/github/repos');
    const second = await client.get('/github/repos');

    expect(base.calls).toHaveLength(1);
    expect(second.data).toEqual(first.data);
  });

  it('deduplicates concurrent identical GETs into one base call', async () => {
    let release;
    const gate = new Promise((resolve) => { release = resolve; });
    const base = createBase(async (config) => {
      await gate;
      return responseFor({ repos: [config.url] }, config);
    });
    const client = makeClient(base);

    const first = client.get('/github/repos');
    const second = client.get('/github/repos');
    release();
    const [r1, r2] = await Promise.all([first, second]);

    expect(base.calls).toHaveLength(1);
    expect(r2.data).toEqual(r1.data);
  });

  it('does not cache POST responses', async () => {
    const base = createBase((config) => responseFor({ ok: true }, config));
    const client = makeClient(base);

    await client.post('/github/connect', { a: 1 });
    await client.post('/github/connect', { a: 1 });

    expect(base.calls).toHaveLength(2);
  });

  it('invalidateCache forces the next GET to hit the base', async () => {
    const base = createBase((config) => responseFor({ n: base.calls.length }, config));
    const client = makeClient(base);

    await client.get('/github/repos');
    await client.get('/github/repos');
    expect(base.calls).toHaveLength(1);

    invalidateCache('/github');
    await client.get('/github/repos');
    expect(base.calls).toHaveLength(2);
  });

  it('does not cache authentication endpoints', async () => {
    const base = createBase((config) => responseFor({ ok: true }, config));
    const client = makeClient(base);

    await client.get('/auth/me');
    await client.get('/auth/me');
    expect(base.calls).toHaveLength(2);
  });

  it('deduplicates concurrent POSTs as well', async () => {
    let release;
    const gate = new Promise((resolve) => { release = resolve; });
    const base = createBase(async (config) => {
      await gate;
      return responseFor({ ok: true }, config);
    });
    const client = makeClient(base);

    const p1 = client.post('/github/connect', { a: 1 });
    const p2 = client.post('/github/connect', { a: 1 });
    release();
    const [r1, r2] = await Promise.all([p1, p2]);

    expect(base.calls).toHaveLength(1);
    expect(r2.data).toEqual(r1.data);
  });

  it('defaults a missing method to GET before the adapter', async () => {
    const base = createBase((config) => responseFor({ ok: true }, config));
    const client = makeClient(base);

    await client.request({ url: '/no-method' });
    expect(base.calls).toHaveLength(1);
    expect(base.calls[0].method).toBe('get');
  });

  it('rejects a missing URL before calling the adapter', async () => {
    const base = createBase((config) => responseFor({ ok: true }, config));
    const client = makeClient(base);

    await expect(client.request({ method: 'get' })).rejects.toMatchObject({
      code: 'ERR_INVALID_REQUEST_CONFIG',
      message: expect.stringContaining('URL'),
    });
    expect(base.calls).toHaveLength(0);
  });

  it('rejects malformed method/URL/headers in the shared interceptor', async () => {
    await expect(requestInterceptor({ url: '/x', method: 123, headers: {} })).rejects.toMatchObject({
      code: 'ERR_INVALID_REQUEST_CONFIG',
      message: expect.stringContaining('method'),
    });
    await expect(requestInterceptor({ url: 42, method: 'get', headers: {} })).rejects.toMatchObject({
      code: 'ERR_INVALID_REQUEST_CONFIG',
      message: expect.stringContaining('URL'),
    });
    await expect(requestInterceptor({ method: 'get', headers: {} })).rejects.toMatchObject({
      code: 'ERR_INVALID_REQUEST_CONFIG',
      message: expect.stringContaining('URL'),
    });
    await expect(requestInterceptor({ url: '/x', method: 'get', headers: 'bad' })).rejects.toMatchObject({
      code: 'ERR_INVALID_REQUEST_CONFIG',
      message: expect.stringContaining('headers'),
    });
  });

  it('preserves method, URL, data, timeout and auth headers for the base adapter', async () => {
    localStorage.setItem('token', 'tok-789');
    const base = createBase((config) => responseFor({ ok: true }, config));
    const client = makeClient(base);

    await client.post('/auth/login', { username: 'alice', password: 'secret123' }, {
      timeout: 60000,
      headers: { 'X-Custom': 'yes' },
    });

    expect(base.calls).toHaveLength(1);
    const cfg = base.calls[0];
    expect(cfg.method).toBe('post');
    expect(cfg.url).toBe('/auth/login');
    expect(typeof cfg.data === 'string' ? JSON.parse(cfg.data) : cfg.data).toEqual({ username: 'alice', password: 'secret123' });
    expect(cfg.timeout).toBe(60000);
    expect(header(cfg.headers, 'Authorization')).toBe('Bearer tok-789');
    expect(header(cfg.headers, 'X-Custom')).toBe('yes');
  });
});