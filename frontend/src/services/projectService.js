import api from './api';

export const getProjects = async () => {
  const res = await api.get('/projects');
  return res.data;
};

export const getProjectOverview = async (projectId, options = {}) => {
  const res = await api.get(`/projects/${projectId}/overview`, options);
  return res.data;
};
