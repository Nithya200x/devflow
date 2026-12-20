export class AuthRequestError extends Error {
  constructor(code, message, { status, response } = {}) {
    super(message);
    this.name = 'AuthRequestError';
    this.code = code;
    if (status !== undefined) this.status = status;
    if (response !== undefined) this.response = response;
  }
}

export const INVALID_AUTH_RESPONSE = 'INVALID_AUTH_RESPONSE';
export const AUTH_STORAGE_ERROR = 'AUTH_STORAGE_ERROR';

export const isTimeoutOrAbort = (err) =>
  !err?.response &&
  (err?.code === 'ECONNABORTED' ||
    err?.code === 'ERR_TIMEOUT' ||
    /timeout|aborted/i.test(err?.message || ''));

const isNetworkError = (err) => !err?.response && err?.code === 'ERR_NETWORK';

const safeUrl = (url) => (typeof url === 'string' ? url.split('?')[0] : null);

export const logAuthFailure = (context, err) => {
  console.warn('[auth] login request failed', {
    context,
    name: err?.name || 'Unknown',
    code: err?.code || null,
    status: err?.response?.status ?? null,
    url: safeUrl(err?.config?.url),
    timeout: isTimeoutOrAbort(err),
  });
};

export const describeLoginError = (err) => {
  if (err?.code === AUTH_STORAGE_ERROR) {
    return 'Could not save your session in this browser. Allow site data for this site and try again.';
  }
  if (err?.code === INVALID_AUTH_RESPONSE) {
    return 'The server returned an unexpected response. Please try again.';
  }
  if (err?.response) {
    const status = err.response.status;
    const message = err.response.data?.msg;
    if (status === 401 || status === 403) return message || 'Invalid username or password.';
    if (status === 429) return 'Too many sign-in attempts. Please wait a moment and try again.';
    if (status >= 500) return 'Server error. Please try again in a moment.';
    if (status === 400) return message || 'Invalid request. Please check your input.';
    return message || 'Login failed. Please try again.';
  }
  if (isTimeoutOrAbort(err)) {
    return 'The server is warming up or taking longer than usual. Please try again in a moment.';
  }
  if (isNetworkError(err)) {
    return 'Cannot connect to server. Please ensure the backend is running.';
  }
  return 'We could not sign you in. Please try again.';
};