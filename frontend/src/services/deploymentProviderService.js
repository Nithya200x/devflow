import api from './api';

export const getDeployments = (params = {}) => 
  api.get('/deployments/providers/deployments', { params }).then(r => r.data);

export const syncDeployments = (data = {}) => 
  api.post('/deployments/providers/sync', data).then(r => r.data);

export const getProviderStatus = () => 
  api.get('/deployments/providers/status').then(r => r.data);