import api from './api';

export const getDeployments = async (params = {}) => {
  const res = await api.get('/deployments', { params });
  return res.data;
};

export const getLatestDeployment = async (projectId) => {
  const res = await api.get('/deployments/latest', { params: { project_id: projectId } });
  return res.data;
};

export const getDeployment = async (deploymentId) => {
  const res = await api.get(`/deployments/${deploymentId}`);
  return res.data;
};

export const createDeployment = async ({ project_id, branch, commit_sha, environment, demo_mode, force_failure }) => {
  const res = await api.post('/deployments', { project_id, branch, commit_sha, environment, demo_mode, force_failure });
  return res.data;
};

export const rollbackDeployment = async (deploymentId) => {
  const res = await api.post(`/deployments/${deploymentId}/rollback`);
  return res.data;
};

export const getDeploymentLogs = async (deploymentId) => {
  const res = await api.get(`/deployments/${deploymentId}/logs`);
  return res.data;
};
