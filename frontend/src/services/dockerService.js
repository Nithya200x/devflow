import api from './api';

export const getDockerHealth = () =>
  api.get('/docker/health').then(r => r.data);
