import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '/api';

const apiClient = axios.create({
  baseURL: API_BASE_URL
});

let authToken = null;

export function setAuthToken(token) {
  authToken = token;
}

apiClient.interceptors.request.use((config) => {
  if (authToken) {
    config.headers = {
      ...config.headers,
      Authorization: `Bearer ${authToken}`,
    };
  }
  return config;
});

export async function fetchFiles({ skip = 0, limit = 10 } = {}) {
  const response = await apiClient.get('/files/', {
    params: { skip, limit },
  });
  return response.data;
}

export async function uploadFile(
  { file, description },
  { onUploadProgress } = {},
) {
  const formData = new FormData();
  formData.append('file', file);
  if (description) {
    formData.append('description', description);
  }

  const response = await apiClient.post('/files/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (event) => {
      if (typeof onUploadProgress === 'function') {
        const total = event.total ?? event.target?.getResponseHeader?.('content-length');
        if (total) {
          const percent = Math.round((event.loaded / total) * 100);
          onUploadProgress(Math.min(100, percent), event);
        } else {
          onUploadProgress(null, event);
        }
      }
    },
  });
  return response.data;
}

export async function deleteFile(fileId) {
  await apiClient.delete(`/files/${fileId}`);
}

export function getDownloadUrl(fileId) {
  const base = API_BASE_URL.replace(/\/$/, '');
  return `${base}/files/${fileId}/download`;
}

