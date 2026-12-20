import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import api from '../services/api';
import { login, register } from '../services/authService';

describe('authService cold-start timeouts', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('api default timeout is cold-start friendly (30s)', () => {
    expect(api.defaults.timeout).toBe(30000);
  });

  it('login requests a 60s timeout to survive Render cold starts', async () => {
    const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { access_token: 't', user: {} } });
    await login('alice', 'secret123');
    expect(post).toHaveBeenCalledWith(
      '/auth/login',
      { username: 'alice', password: 'secret123' },
      { timeout: 60000 },
    );
  });

  it('register requests a 60s timeout', async () => {
    const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { access_token: 't', user: {} } });
    await register({ name: 'A', email: 'a@b.c', username: 'a', password: 'secret123' });
    expect(post).toHaveBeenCalledWith(
      '/auth/register',
      { name: 'A', email: 'a@b.c', username: 'a', password: 'secret123' },
      { timeout: 60000 },
    );
  });

  it('rejects a login response missing access_token', async () => {
    vi.spyOn(api, 'post').mockResolvedValue({ data: { user: { username: 'alice' } } });
    await expect(login('alice', 'secret123')).rejects.toMatchObject({ code: 'INVALID_AUTH_RESPONSE' });
  });

  it('rejects a login response missing user', async () => {
    vi.spyOn(api, 'post').mockResolvedValue({ data: { access_token: 't' } });
    await expect(login('alice', 'secret123')).rejects.toMatchObject({ code: 'INVALID_AUTH_RESPONSE' });
  });

  it('rejects a malformed register response', async () => {
    vi.spyOn(api, 'post').mockResolvedValue({ data: {} });
    await expect(register({ name: 'A', email: 'a@b.c', username: 'a', password: 'secret123' })).rejects.toMatchObject({
      code: 'INVALID_AUTH_RESPONSE',
    });
  });

  it('propagates HTTP 401 without rewrapping it', async () => {
    const error = { response: { status: 401, data: { msg: 'Invalid credentials' } } };
    vi.spyOn(api, 'post').mockRejectedValue(error);
    await expect(login('alice', 'secret123')).rejects.toBe(error);
  });

  it('propagates HTTP 500 without rewrapping it', async () => {
    const error = { response: { status: 500, data: {} } };
    vi.spyOn(api, 'post').mockRejectedValue(error);
    await expect(login('alice', 'secret123')).rejects.toBe(error);
  });
});