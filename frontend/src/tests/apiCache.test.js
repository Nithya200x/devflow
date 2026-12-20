import { describe, it, expect, vi, beforeEach } from 'vitest';

let reqInterceptor;
let resInterceptor;
const axiosRequest = vi.fn();

vi.mock('axios', () => {
  const instance = {
    interceptors: {
      request: { use: (fn) => { reqInterceptor = fn; } },
      response: { use: (ok) => { resInterceptor = ok; } },
    },
  };
  return {
    default: { create: () => instance, request: (...args) => axiosRequest(...args) },
    __esModule: true,
  };
});

// Import once so interceptors are captured; api.js calls module-level axios.request.
const api = await import('../services/api');
const { invalidateCache, clearCache } = api;

const httpResponse = (data, url, method = 'get') => ({
  data, status: 200, statusText: 'OK', config: { url, method },
});

describe('api interceptor cache/dedupe/invalidate', () => {
  beforeEach(() => {
    clearCache();
    axiosRequest.mockReset();
    expect(reqInterceptor).toBeTypeOf('function');
    expect(resInterceptor).toBeTypeOf('function');
  });

  it('does not throw when request method is undefined (latent .toUpperCase)', () => {
    const config = { url: '/github/repos', method: undefined, headers: {} };
    expect(() => reqInterceptor(config)).not.toThrow();
  });

  it('does not throw when method is an empty string', () => {
    const config = { url: '/github/repos', method: '', headers: {} };
    expect(() => reqInterceptor(config)).not.toThrow();
  });

  it('does not throw when method is missing on the response side (re-cache)', () => {
    const synthetic = { data: [], status: 200, config: { url: '/github/repos', method: undefined } };
    expect(() => resInterceptor(synthetic)).not.toThrow();
  });

  it('dedupes concurrent identical GETs into one network call', async () => {
    axiosRequest.mockResolvedValue(httpResponse([{ id: 1 }], '/github/repos'));
    const [r1, r2] = await Promise.all([
      reqInterceptor({ url: '/github/repos', method: 'get', headers: {} }),
      reqInterceptor({ url: '/github/repos', method: 'get', headers: {} }),
    ]);
    expect(axiosRequest).toHaveBeenCalledTimes(1);
    expect(r2.data).toEqual(r1.data);
  });

  it('serves a second sequential GET from cache without a network call', async () => {
    axiosRequest.mockResolvedValue(httpResponse([{ id: 1 }], '/github/repos'));
    const p1 = reqInterceptor({ url: '/github/repos', method: 'get', headers: {} });
    const first = await p1;
    resInterceptor(first);
    const p2 = reqInterceptor({ url: '/github/repos', method: 'get', headers: {} });
    const second = await p2;
    expect(axiosRequest).toHaveBeenCalledTimes(1);
    expect(second.data).toEqual(first.data);
  });

  it('does not cache POST requests', async () => {
    axiosRequest.mockResolvedValue(httpResponse({ ok: true }, '/github/connect', 'post'));
    const p1 = reqInterceptor({ url: '/github/connect', method: 'post', headers: {} });
    const r1 = await p1;
    resInterceptor(r1);
    const p2 = reqInterceptor({ url: '/github/connect', method: 'post', headers: {} });
    await p2;
    expect(axiosRequest).toHaveBeenCalledTimes(2);
  });

  it('invalidateCache removes cached GETs so the next fetch hits the network', async () => {
    axiosRequest.mockResolvedValueOnce(httpResponse([{ id: 1 }], '/github/repos'));
    const p1 = reqInterceptor({ url: '/github/repos', method: 'get', headers: {} });
    const first = await p1;
    resInterceptor(first);
    await reqInterceptor({ url: '/github/repos', method: 'get', headers: {} }); // cache hit
    expect(axiosRequest).toHaveBeenCalledTimes(1);

    invalidateCache('/github');
    axiosRequest.mockResolvedValueOnce(httpResponse([{ id: 2 }], '/github/repos'));
    const p2 = reqInterceptor({ url: '/github/repos', method: 'get', headers: {} });
    const refreshed = await p2;
    resInterceptor(refreshed);
    expect(axiosRequest).toHaveBeenCalledTimes(2);
    expect(refreshed.data).toEqual([{ id: 2 }]);
  });
});