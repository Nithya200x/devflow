import api from './api';

export const getKubernetesHealth = () =>
  api.get('/kubernetes/health').then(r => r.data);

export const listPods = (params = {}) =>
  api.get('/kubernetes/pods', { params }).then(r => r.data);

export const listDeployments = (params = {}) =>
  api.get('/kubernetes/deployments', { params }).then(r => r.data);

export const listServices = (params = {}) =>
  api.get('/kubernetes/services', { params }).then(r => r.data);
