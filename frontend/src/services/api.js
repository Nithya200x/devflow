import axios from 'axios';
import config from '../config/config';
import { clearAuthStorage } from '../utils/helpers';

const api = axios.create({
  baseURL: config.API_URL,
});

api.interceptors.request.use((reqConfig) => {
  const token = localStorage.getItem('token');
  if (token) {
    reqConfig.headers.Authorization = `Bearer ${token}`;
  }
  return reqConfig;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      const data = error.response.data;
      const errorCode = data?.error_code;
      if (errorCode === 'GITHUB_TOKEN_INVALID') {
        return Promise.reject(error);
      }
      clearAuthStorage();
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

export default api;
