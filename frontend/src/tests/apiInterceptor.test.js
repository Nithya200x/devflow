import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import {
  requestInterceptor,
  responseInterceptor,
  responseErrorInterceptor,
} from '../services/api';

const header = (headers, name) => (headers.get ? headers.get(name) : headers[name]);

describe('api request interceptor configuration', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('preserves method, URL, data and timeout and adds the auth header', () => {
    localStorage.setItem('token', 'tok-1');
    const config = {
      method: 'post',
      url: '/auth/login',
      data: { username: 'alice', password: 'secret123' },
      timeout: 60000,
      headers: { 'X-Custom': 'yes' },
    };
    const result = requestInterceptor(config);
    expect(result).toBe(config);
    expect(result.method).toBe('post');
    expect(result.url).toBe('/auth/login');
    expect(result.data).toEqual({ username: 'alice', password: 'secret123' });
    expect(result.timeout).toBe(60000);
    expect(header(result.headers, 'Authorization')).toBe('Bearer tok-1');
    expect(header(result.headers, 'X-Custom')).toBe('yes');
  });

  it('defaults a missing method to GET', () => {
    const result = requestInterceptor({ url: '/x', headers: {} });
    expect(result.method).toBe('get');
  });

  it('does not add an auth header when localStorage is unavailable', () => {
    const getItem = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new DOMException('denied', 'SecurityError');
    });
    const result = requestInterceptor({ method: 'get', url: '/x', headers: {} });
    expect(header(result.headers, 'Authorization')).toBeUndefined();
    getItem.mockRestore();
  });

  it('rejects missing URL, non-string method and non-string URL with a clear diagnostic', async () => {
    await expect(requestInterceptor({ method: 'get', headers: {} })).rejects.toMatchObject({
      code: 'ERR_INVALID_REQUEST_CONFIG',
      message: expect.stringContaining('URL'),
    });
    await expect(requestInterceptor({ url: '/x', method: 123, headers: {} })).rejects.toMatchObject({
      code: 'ERR_INVALID_REQUEST_CONFIG',
      message: expect.stringContaining('method'),
    });
    await expect(requestInterceptor({ url: 42, method: 'get', headers: {} })).rejects.toMatchObject({
      code: 'ERR_INVALID_REQUEST_CONFIG',
      message: expect.stringContaining('URL'),
    });
  });

  it('passes a 200 through the response interceptor', () => {
    const response = { data: { ok: true }, status: 200, statusText: 'OK', headers: {}, config: { method: 'get', url: '/x' } };
    expect(responseInterceptor(response)).toBe(response);
  });

  it('passes a 500 through the error interceptor without clearing auth', async () => {
    localStorage.setItem('token', 'keep-me');
    const error = { response: { status: 500, data: {} }, config: { method: 'get', url: '/x' } };
    await expect(responseErrorInterceptor(error)).rejects.toBe(error);
    expect(localStorage.getItem('token')).toBe('keep-me');
  });

  it('passes a GITHUB_TOKEN_INVALID 401 through without clearing auth', async () => {
    localStorage.setItem('token', 'keep-me');
    const error = {
      response: { status: 401, data: { error_code: 'GITHUB_TOKEN_INVALID' } },
      config: { method: 'get', url: '/github/status' },
    };
    await expect(responseErrorInterceptor(error)).rejects.toBe(error);
    expect(localStorage.getItem('token')).toBe('keep-me');
  });
});