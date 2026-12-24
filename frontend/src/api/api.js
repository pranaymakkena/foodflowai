import axios from 'axios';

const resolveBaseUrl = () => {
  let url = (process.env.REACT_APP_API_URL || '').trim();

  if (typeof window !== 'undefined') {
    const host = (window.location.hostname || '').toLowerCase();
    const isLocalhost = host === 'localhost' || host === '127.0.0.1';

    if (!isLocalhost) {
      // In production always use the Azure backend, never foodsavo.com
      if (
        !url ||
        url.includes('localhost') ||
        url.includes('127.0.0.1') ||
        url.startsWith('htps:') ||
        url === 'azurewebsites.net' ||
        url === 'https://azurewebsites.net'
      ) {
        return 'https://api.foodsavo.com';
      }
    }
  }

  if (!url) {
    return 'http://localhost:8000';
  }

  // Fix common typo: htps:// -> https://
  if (url.startsWith('htps://')) {
    url = 'https://' + url.slice('htps://'.length);
  } else if (!url.startsWith('http://') && !url.startsWith('https://')) {
    url = 'https://' + url;
  }

  // Remove trailing slashes
  url = url.replace(/\/+$/, '');

  // Enforce HTTPS in production
  if (
    (url.includes('foodsavo.com') || url.includes('.azurewebsites.net')) &&
    url.startsWith('http://')
  ) {
    url = url.replace('http://', 'https://');
  }

  return url;
};

export const BASE_URL = resolveBaseUrl();

export const api = axios.create({ 
  baseURL: BASE_URL,
  withCredentials: false
});

// Add authorization token to all requests
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('access_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Session refresh: access tokens are short-lived. On a 401 we try the refresh token once
// (shared across concurrent requests), retry the original request, and only sign out if
// refreshing fails. Login/signup/refresh endpoints are excluded.
const AUTH_STORAGE_KEYS = ['access_token', 'refresh_token', 'organization_id', 'role', 'user_id'];
let refreshing = null;

const signOutEverywhere = () => {
  AUTH_STORAGE_KEYS.forEach((k) => localStorage.removeItem(k));
  delete api.defaults.headers.common['Authorization'];
  window.dispatchEvent(new Event('foodsavo:auth-logout'));
};

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const status = error.response?.status;
    const original = error.config || {};
    const url = original.url || '';
    const isAuthEndpoint = ['/auth/login', '/auth/signup', '/auth/refresh', '/auth/accept-invite'].some((p) => url.includes(p));
    if (status !== 401 || isAuthEndpoint) return Promise.reject(error);

    const refreshToken = localStorage.getItem('refresh_token');
    if (!refreshToken || original._retried) {
      signOutEverywhere();
      return Promise.reject(error);
    }
    try {
      refreshing = refreshing || axios.post(`${BASE_URL}/auth/refresh`, { refresh_token: refreshToken })
        .then((r) => {
          localStorage.setItem('access_token', r.data.access_token);
          localStorage.setItem('refresh_token', r.data.refresh_token);
          return r.data.access_token;
        })
        .finally(() => { refreshing = null; });
      const token = await refreshing;
      original._retried = true;
      original.headers = { ...(original.headers || {}), Authorization: `Bearer ${token}` };
      return api(original);
    } catch (e) {
      signOutEverywhere();
      return Promise.reject(error);
    }
  }
);

/**
 * Ping /healthz repeatedly until the server responds or we exceed maxWaitMs.
 *
 * @param {object}   opts
 * @param {number}   opts.maxWaitMs       Total time to keep trying (default 60 s)
 * @param {number}   opts.pollIntervalMs  Gap between attempts (default 4 s)
 * @param {number}   opts.attemptTimeoutMs Per-request timeout (default 5 s)
 * @param {Function} opts.onStatus        Called with a status string each attempt,
 *                                        e.g. (msg) => setLoadingMsg(msg)
 * @returns {Promise<boolean>}  true = server is up, false = gave up
 */
export const wakeupServer = async ({
  maxWaitMs = 60000,
  pollIntervalMs = 4000,
  attemptTimeoutMs = 5000,
  onStatus = null,
} = {}) => {
  const deadline = Date.now() + maxWaitMs;
  let attempt = 0;

  while (Date.now() < deadline) {
    attempt += 1;
    if (onStatus) onStatus('Connecting…');
    try {
      await axios.get(`${BASE_URL}/healthz`, { timeout: attemptTimeoutMs });
      return true; // server is awake
    } catch {
      // still starting — wait before next attempt
      const remaining = deadline - Date.now();
      if (remaining <= 0) break;
      await new Promise(r => setTimeout(r, Math.min(pollIntervalMs, remaining)));
    }
  }

  return false; // timed out
};

/**
 * Safely parse any API error (including FastAPI / Pydantic 422 arrays)
 * into a human-readable string so React never crashes with Error #31.
 */
export const parseApiError = (err, fallback = 'An unexpected error occurred') => {
  if (!err) return fallback;
  const status = err.response?.status;
  const detail = err.response?.data?.detail;
  // FoodSavo's own 502/503 replies (e.g. "Razorpay is not accepting payments") carry a JSON detail;
  // Azure's gateway errors while the server restarts don't.
  if ((status === 502 || status === 503 || status === 504) && typeof detail !== 'string') {
    return 'The backend server is temporarily unavailable. Please wait 10–15 seconds and try again.';
  }
  if (!detail) {
    if (err.message && typeof err.message === 'string') return err.message;
    return fallback;
  }
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail
      .map(d => {
        if (typeof d === 'string') return d;
        if (d && typeof d === 'object') {
          const loc = Array.isArray(d.loc) ? d.loc.filter(x => x !== 'body').join('.') : '';
          const msg = d.msg || JSON.stringify(d);
          return loc ? `${loc}: ${msg}` : msg;
        }
        return String(d);
      })
      .join('; ');
  }
  if (typeof detail === 'object') {
    return detail.message || detail.msg || JSON.stringify(detail);
  }
  return String(detail);
};

// Dashboard
export const getDashboardStats = () => api.get('/dashboard/stats');
export const getMealHistory = (days = 30) => api.get(`/dashboard/history?days=${days}`);

// Subscription
export const getSubscriptionStatus = () => api.get('/subscriptions/current/status');

// Top menu items
export const getTopMenuItems = (limit = 3) => api.get(`/dashboard/top-menu-items?limit=${limit}`);

// Predictions
export const getUpcomingPredictions = (locationId = 1) => api.get(`/predictions/upcoming?location_id=${locationId}`);
export const makePrediction = (data) => api.post('/predictions/', data);

// Meals
export const getMeals = (limit = 50) => api.get(`/meals/?limit=${limit}`);
export const createMealLog = (data) => api.post('/meals/', data);

// Feedback
export const submitFeedback = (data) => api.post('/feedback/', data);
export const getAccuracy = () => api.get('/feedback/accuracy');

// Inventory upload
export const uploadInventoryFile = (locationId, file) => {
  const form = new FormData();
  form.append('location_id', locationId);
  form.append('file', file);
  return api.post('/inventory/upload', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
};

// Sales data upload
export const uploadSalesFile = (file) => {
  const form = new FormData();
  form.append('file', file);
  return api.post('/meals/upload', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
};

// Menu & Ingredients management
export const getMenus = (locationId) => api.get(`/menu/${locationId}`);
export const createMenu = (data) => api.post('/menu/', data);
export const addMenuItem = (menuId, data) => api.post(`/menu/items/${menuId}`, data);
export const getIngredients = () => api.get('/menu/ingredients');
export const createIngredient = (data) => api.post('/menu/ingredients', data);

// POS Integrations
export const getPOSConnections = () => api.get('/pos-integrations/');
export const connectPOS = (data) => api.post('/pos-integrations/connect', data);
export const getPOSConnection = (connectionId) => api.get(`/pos-integrations/${connectionId}`);
export const disconnectPOS = (connectionId) => api.delete(`/pos-integrations/${connectionId}`);
export const testPOSConnection = (connectionId) => api.post(`/pos-integrations/${connectionId}/test`);
export const syncPOSData = (connectionId, syncDate = null) => {
  const params = syncDate ? { sync_date: syncDate } : {};
  return api.post(`/pos-integrations/${connectionId}/sync`, {}, { params });
};
export const getLocationPOSConnections = (locationId) => api.get(`/pos-integrations/location/${locationId}/active`);

// Auth — password reset
export const forgotPassword = (email) => api.post('/auth/forgot-password', { email });
export const resetPassword = (token, newPassword) => api.post('/auth/reset-password', { token, new_password: newPassword });
export const changePassword = (currentPassword, newPassword) => api.post('/auth/change-password', { current_password: currentPassword, new_password: newPassword });

// Organization management
export const getOrganization = () => api.get('/organizations/me');
export const updateOrganization = (data) => api.put('/organizations/me', data);
export const getOrgOverview = (orgId) => api.get(`/organizations/${orgId}/overview`);

// Regions
export const getRegions = (orgId) => api.get(`/organizations/${orgId}/regions`);
export const createRegion = (orgId, data) => api.post(`/organizations/${orgId}/regions`, data);
export const updateRegion = (orgId, regionId, data) => api.put(`/organizations/${orgId}/regions/${regionId}`, data);
export const deleteRegion = (orgId, regionId) => api.delete(`/organizations/${orgId}/regions/${regionId}`);

// Locations
export const getLocations = (orgId) => api.get(`/organizations/${orgId}/locations`);
export const createLocation = (orgId, data) => api.post(`/organizations/${orgId}/locations`, data);
export const updateLocation = (orgId, locationId, data) => api.put(`/organizations/${orgId}/locations/${locationId}`, data);

// Users (team management)
export const getUsers = (orgId) => api.get(`/organizations/${orgId}/users`);
export const inviteUser = (orgId, data) => api.post(`/organizations/${orgId}/users`, data);
export const updateUserRole = (orgId, userId, newRole) =>
  api.put(`/organizations/${orgId}/users/${userId}/role?new_role=${newRole}`);

// Waste tracking
export const getWasteRecords = (params = {}) => api.get('/waste/', { params });
export const createWasteRecord = (data) => api.post('/waste/', data);
export const getWasteSummary = (params = {}) => api.get('/waste/summary', { params });
export const deleteWasteRecord = (recordId) => api.delete(`/waste/${recordId}`);

// Import job history
export const getImportJobs = (params = {}) => api.get('/imports/', { params });
export const getImportJob = (jobId) => api.get(`/imports/${jobId}`);

// ROI
export const getRoiSummary = (params = {}) => api.get('/roi/summary', { params });
export const getRoiMonthlyBreakdown = (months = 6) => api.get(`/roi/monthly-breakdown?months=${months}`);

// Purchasing recommendations
export const getPurchasingRecommendations = (locationId, horizonDays = 7) =>
  api.get(`/purchasing/recommendations?location_id=${locationId}&horizon_days=${horizonDays}`);

// Import wizard
export const previewImport = (importType, file) => {
  const form = new FormData();
  form.append('import_type', importType);
  form.append('file', file);
  return api.post('/importer/preview', form, { headers: { 'Content-Type': 'multipart/form-data' } });
};
export const confirmImport = (data) => api.post('/importer/confirm', data);
export const getImportTemplates = () => api.get('/importer/templates');
