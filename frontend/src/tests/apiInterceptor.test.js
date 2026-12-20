import { describe, it, expect, vi, beforeEach } from 'vitest';

let reqInterceptor;
let resInterceptor;
let resErrorInterceptor;
const axiosRequest = vi.fn();

vi.mock('axios', () => {
  const instance = {
    interceptors: {
      request: { use: (fn) => { reqInterceptor = fn; } },
      response: { use: (ok, err) => { resInterceptor = ok; resErrorInterceptor = err; } },
    },
  };
  return {
    default: { create: () => instance, request: (...args) => axiosRequest(...args) },
    __esModule: true,
  };
});

const api = await import('../services/api');
const { clearCache } = api;

const httpResponse = (data, url, method = 'get') => ({
  data,
  status: 200,
  statusText: 'OK',
  config: { url, method },
});

beforeEach(() => {
  clearCache();
  axiosRequest.mockReset();
  localStorage.clear();
  expect(reqInterceptor).toBeTypeOf('function');
  expect(resInterceptor).toBeTypeOf('function');
  expect(resErrorInterceptor).toBeTypeOf('function');
});

describe('api interceptor error handling', () => {
  it('continues without an auth header when localStorage is unavailable', async () => {
    const getItem = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new DOMException('denied', 'SecurityError');
    });
    axiosRequest.mockResolvedValue(httpResponse({ ok: true }, '/auth/login', 'post'));
    const config = { url: '/auth/login', method: 'post', headers: {} };

    const response = await reqInterceptor(config);

    expect(response.status).toBe(200);
    expect(axiosRequest).toHaveBeenCalledTimes(1);
    expect(axiosRequest.mock.calls[0][0].headers.Authorization).toBeUndefined();
    getItem.mockRestore();
  });

  it('passes a 200 response through the response interceptor unchanged', () => {
    const response = httpResponse({ access_token: 't', user: {} }, '/auth/login', 'post');
    expect(resInterceptor(response)).toBe(response);
  });

  it('propagates a 500 through the error interceptor without clearing auth', async () => {
    localStorage.setItem('token', 'keep-me');
    const error = { response: { status: 500, data: {} }, config: { url: '/auth/login', method: 'post' } };

    await expect(resErrorInterceptor(error)).rejects.toBe(error);
    expect(localStorage.getItem('token')).toBe('keep-me');
  });

  it('passes a GITHUB_TOKEN_INVALID 401 through without clearing auth', async () => {
    localStorage.setItem('token', 'keep-me');
    const error = {
      response: { status: 401, data: { error_code: 'GITHUB_TOKEN_INVALID' } },
      config: { url: '/github/status', method: 'get' },
    };

    await expect(resErrorInterceptor(error)).rejects.toBe(error);
    expect(localStorage.getItem('token')).toBe('keep-me');
  });
});