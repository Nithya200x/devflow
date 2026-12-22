import api from './api';

export const getOrchestrationDashboard = () =>
  api.get('/orchestration/dashboard').then(r => r.data);

export const getIncidents = (params = {}) =>
  api.get('/orchestration/incidents', { params }).then(r => r.data);

export const getIncident = (id) =>
  api.get(`/orchestration/incidents/${id}`).then(r => r.data);

export const resolveIncident = (id, notes = '') =>
  api.post(`/orchestration/incidents/${id}/resolve`, { notes }).then(r => r.data);

export const getEventHistory = (params = {}, options = {}) =>
  api.get('/orchestration/history', { params, ...options }).then(r => r.data);

export const triggerAnalysis = (incidentId) =>
  api.post(`/orchestration/incidents/${incidentId}/analyze`).then(r => r.data);

export const getAnalysis = (incidentId) =>
  api.get(`/orchestration/incidents/${incidentId}/analysis`).then(r => r.data);

export const listAnalyses = () =>
  api.get('/orchestration/ai/analyses').then(r => r.data);

export const listDbAnalyses = () =>
  api.get('/orchestration/ai/analyses/db').then(r => r.data);

export const getNotificationProviders = () =>
  api.get('/orchestration/notifications/providers').then(r => r.data);

export const updateNotificationProvider = (providerName, payload) =>
  api.patch(`/orchestration/notifications/providers/${providerName}`, payload).then(r => r.data);

export const sendTestNotification = (payload = {}) =>
  api.post('/orchestration/notifications/test', payload).then(r => r.data);

export const getNotificationLogs = (limit = 50) =>
  api.get('/orchestration/notifications/logs', { params: { limit } }).then(r => r.data);

export const analyzeRepository = (projectId) =>
  api.post(`/orchestration/ai/analyze-repository/${projectId}`).then(r => r.data);

export const getRepositoryAnalysis = (projectId) =>
  api.get(`/orchestration/ai/analyze-repository/${projectId}`).then(r => r.data);
