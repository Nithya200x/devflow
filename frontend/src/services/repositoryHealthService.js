import api from './api';

export const getHealthScore = (projectId, options = {}) =>
  api.get(`/health/score/${projectId}`, options).then(r => r.data);

export const listHealthScores = () =>
  api.get('/health/score').then(r => r.data);
