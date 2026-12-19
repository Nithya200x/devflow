import api from './api';

export const getAnalyticsDashboard = (days = 7) =>
  api.get('/analytics/dashboard', { params: { days } }).then(r => r.data);

export const getMetricsSummary = () =>
  api.get('/metrics/summary').then(r => r.data);
