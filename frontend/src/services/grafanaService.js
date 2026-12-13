import api from './api';

export const getGrafanaHealth = () =>
  api.get('/grafana/health').then(r => r.data);

export const listDashboards = () =>
  api.get('/grafana/dashboards').then(r => r.data);

export const listDatasources = () =>
  api.get('/grafana/datasources').then(r => r.data);
