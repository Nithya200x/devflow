import api from './api';

export const getMetricsSummary = (options = {}) =>
  api.get('/metrics/summary', options).then(r => r.data);
