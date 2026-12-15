import axios from 'axios';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

const ACCESS_KEY = 'bta_access_token';
const REFRESH_KEY = 'bta_refresh_token';

const authListeners = new Set();

export function onAuthEvent(listener) {
  authListeners.add(listener);
  return () => authListeners.delete(listener);
}

function emitAuthEvent(event) {
  authListeners.forEach((listener) => listener(event));
}

export function getAccessToken() {
  return localStorage.getItem(ACCESS_KEY) || '';
}

export function getRefreshToken() {
  return localStorage.getItem(REFRESH_KEY) || '';
}

export function setTokens({ access, refresh }) {
  if (access) localStorage.setItem(ACCESS_KEY, access);
  if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
  emitAuthEvent({ type: 'TOKENS_UPDATED', access, refresh });
}

export function clearTokens() {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
  emitAuthEvent({ type: 'TOKENS_CLEARED' });
}

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
});

const AUTH_SKIP_REFRESH_PATHS = [
  '/api/v1/accounts/login/',
  '/api/v1/accounts/token/',
  '/api/v1/accounts/token/refresh/',
  '/api/v1/accounts/demo/login/',
  '/api/v1/demo/login/',
  '/api/accounts/login/',
  '/api/accounts/token/',
  '/api/accounts/token/refresh/',
  '/api/accounts/demo/login/',
  '/api/demo/login/',
];

let isRefreshing = false;
let failedQueue = [];

function processQueue(error, newAccessToken = null) {
  failedQueue.forEach((promise) => {
    if (error) {
      promise.reject(error);
    } else {
      promise.resolve(newAccessToken);
    }
  });
  failedQueue = [];
}

apiClient.interceptors.request.use(
  (config) => {
    const token = getAccessToken();
    if (token) {
      config.headers = config.headers || {};
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const statusCode = error.response?.status;
    const requestUrl = originalRequest?.url || '';

    const shouldSkip = AUTH_SKIP_REFRESH_PATHS.some((path) =>
      requestUrl.includes(path)
    );

    if (statusCode !== 401 || !originalRequest || originalRequest._retry || shouldSkip) {
      return Promise.reject(error);
    }

    const refreshToken = getRefreshToken();
    if (!refreshToken) {
      clearTokens();
      return Promise.reject(error);
    }

    if (isRefreshing) {
      return new Promise((resolve, reject) => {
        failedQueue.push({ resolve, reject });
      })
        .then((newToken) => {
          originalRequest.headers.Authorization = `Bearer ${newToken}`;
          return apiClient(originalRequest);
        })
        .catch((queueErr) => Promise.reject(queueErr));
    }

    originalRequest._retry = true;
    isRefreshing = true;

    try {
      const refreshResp = await axios.post(
        `${API_BASE_URL}/api/v1/accounts/token/refresh/`,
        { refresh: refreshToken },
        { headers: { 'Content-Type': 'application/json' } }
      );
      const { access, refresh } = refreshResp.data?.data || {};
      if (!access) {
        throw new Error('Refresh response missing access token.');
      }
      setTokens({ access, refresh: refresh || refreshToken });
      processQueue(null, access);
      originalRequest.headers.Authorization = `Bearer ${access}`;
      return apiClient(originalRequest);
    } catch (refreshError) {
      processQueue(refreshError, null);
      clearTokens();
      return Promise.reject(refreshError);
    } finally {
      isRefreshing = false;
    }
  }
);

export const healthApi = {
  check: () => apiClient.get('/api/v1/health/'),
};

export const authApi = {
  login: (payload) => apiClient.post('/api/v1/accounts/token/', payload),
  refreshToken: (refresh) =>
    apiClient.post('/api/v1/accounts/token/refresh/', { refresh }),
  logout: (refresh) => apiClient.post('/api/v1/accounts/logout/', { refresh }),
  registerPassenger: (payload) => apiClient.post('/api/v1/accounts/register/', payload),
  getProfile: () => apiClient.get('/api/v1/accounts/profile/'),
  updateProfile: (payload) => apiClient.patch('/api/v1/accounts/profile/update/', payload),
  changePassword: (payload) => apiClient.post('/api/v1/accounts/change-password/', payload),
  getAdminUsers: () => apiClient.get('/api/v1/accounts/admin/users/'),
};

export const operatorApi = {
  register: (payload) => apiClient.post('/api/v1/operators/register/', payload),
  getMyProfile: () => apiClient.get('/api/v1/operators/me/'),
  createMyProfile: (payload) => apiClient.post('/api/v1/operators/me/', payload),
  updateMyProfile: (payload) => apiClient.patch('/api/v1/operators/me/', payload),
  checkWorkspace: () => apiClient.get('/api/v1/operators/workspace/'),
  listProfiles: (approvalStatus = '') =>
    apiClient.get('/api/v1/operators/profiles/', {
      params: approvalStatus ? { approval_status: approvalStatus } : {},
    }),
  approve: (profileId) =>
    apiClient.post(`/api/v1/operators/profiles/${profileId}/approve/`),
  reject: (profileId, reason) =>
    apiClient.post(`/api/v1/operators/profiles/${profileId}/reject/`, { reason }),
};

export const demoApi = {
  login: (payload, internalKey) =>
    apiClient.post('/api/v1/demo/login/', payload, {
      headers: internalKey ? { 'X-Demo-Internal-Key': internalKey } : {},
    }),
  getStatus: () => apiClient.get('/api/v1/demo/status/'),
};

export const notificationApi = {
  listAlerts: () => apiClient.get('/api/v1/notifications/alerts/'),
};

export const fleetApi = {
  list: () => apiClient.get('/api/v1/buses/'),
  create: (payload) => apiClient.post('/api/v1/buses/', payload),
  update: (id, payload) => apiClient.patch(`/api/v1/buses/${id}/`, payload),
  remove: (id) => apiClient.delete(`/api/v1/buses/${id}/`),
};

export const routeApi = {
  list: () => apiClient.get('/api/v1/routes/'),
  detail: (id) => apiClient.get(`/api/v1/routes/${id}/`),
  search: (q) => apiClient.get('/api/v1/routes/search/', { params: { q } }),
  stops: (id) => apiClient.get(`/api/v1/routes/${id}/stops/`),
  map: (id) => apiClient.get(`/api/v1/routes/${id}/map/`),
  eligibility: (id) => apiClient.get(`/api/v1/routes/${id}/eligibility/`),
  approve: (id) => apiClient.post(`/api/v1/routes/${id}/approve/`),
  reject: (id, rejection_reason) =>
    apiClient.post(`/api/v1/routes/${id}/reject/`, { rejection_reason }),
  submit: (id) => apiClient.post(`/api/v1/routes/${id}/submit/`),
  verify: (id, payload) => apiClient.post(`/api/v1/routes/${id}/verify/`, payload),
  verifyStop: (routeId, stopId, payload) =>
    apiClient.post(`/api/v1/routes/${routeId}/stops/${stopId}/verify/`, payload),
  create: (payload) => apiClient.post('/api/v1/routes/', payload),
  update: (id, payload) => apiClient.patch(`/api/v1/routes/${id}/`, payload),
  remove: (id) => apiClient.delete(`/api/v1/routes/${id}/`),
  listStops: (routeId) => apiClient.get(`/api/v1/routes/${routeId}/stops/`),
  createStop: (routeId, payload) => apiClient.post(`/api/v1/routes/${routeId}/stops/`, payload),
  removeStop: (routeId, stopId) =>
    apiClient.delete(`/api/v1/routes/${routeId}/stops/${stopId}/`),
  reorderStops: (routeId, stopIds) =>
    apiClient.post(`/api/v1/routes/${routeId}/stops/reorder/`, { stop_ids: stopIds }),
  listSchedules: () => apiClient.get('/api/v1/routes/schedules/'),
  createSchedule: (payload) => apiClient.post('/api/v1/routes/schedules/', payload),
  updateSchedule: (id, payload) => apiClient.patch(`/api/v1/routes/schedules/${id}/`, payload),
  removeSchedule: (id) => apiClient.delete(`/api/v1/routes/schedules/${id}/`),
};

export const geographyApi = {
  demo: () => apiClient.get('/api/v1/geography/demo/'),
  adminList: () => apiClient.get('/api/v1/geography/admin/'),
  states: (search = '') =>
    apiClient.get('/api/v1/geography/states/', { params: search ? { search } : {} }),
  districts: (search = '') =>
    apiClient.get('/api/v1/geography/districts/', { params: search ? { search } : {} }),
  cities: (search = '') =>
    apiClient.get('/api/v1/geography/cities/', { params: search ? { search } : {} }),
  locations: (search = '') =>
    apiClient.get('/api/v1/geography/locations/', { params: search ? { search } : {} }),
  stops: (search = '', city = '') =>
    apiClient.get('/api/v1/geography/stops/', {
      params: { ...(search ? { search } : {}), ...(city ? { city } : {}) },
    }),
  search: (q) =>
    apiClient.get('/api/v1/geography/search/', { params: { q } }),
  pickupPoints: (search = '') =>
    apiClient.get('/api/v1/geography/pickup-points/', {
      params: search ? { search } : {},
    }),
  adminCreate: (modelName, payload) =>
    apiClient.post(`/api/v1/geography/admin/${modelName}/`, payload),
  adminUpdate: (modelName, id, payload) =>
    apiClient.patch(`/api/v1/geography/admin/${modelName}/${id}/`, payload),
  adminVerify: (modelName, id, payload) =>
    apiClient.post(`/api/v1/geography/admin/${modelName}/${id}/verify/`, payload),
  adminReject: (modelName, id, payload) =>
    apiClient.post(`/api/v1/geography/admin/${modelName}/${id}/reject/`, payload),
  countries: (search = '') =>
    apiClient.get('/api/v1/geography/countries/', { params: search ? { search } : {} }),
  towns: (district = '', search = '') =>
    apiClient.get('/api/v1/geography/towns/', {
      params: { ...(district ? { district } : {}), ...(search ? { search } : {}) },
    }),
  villages: (district = '', search = '') =>
    apiClient.get('/api/v1/geography/villages/', {
      params: { ...(district ? { district } : {}), ...(search ? { search } : {}) },
    }),
};

export const bookingApi = {
  listJourneyRequests: () => apiClient.get('/api/v1/bookings/journey-requests/'),
  createJourneyRequest: (payload) =>
    apiClient.post('/api/v1/bookings/journey-requests/', payload),
};

export function extractApiErrorMessage(err, fallback = 'Request failed.') {
  const data = err?.response?.data;
  if (!data) return err?.message || fallback;
  if (typeof data.message === 'string' && data.errors) {
    const firstKey = Object.keys(data.errors)[0];
    if (firstKey) {
      const val = data.errors[firstKey];
      if (Array.isArray(val) && val.length > 0) return `${firstKey}: ${val[0]}`;
      if (typeof val === 'string') return val;
    }
    return data.message;
  }
  return data.message || fallback;
}

export default apiClient;
