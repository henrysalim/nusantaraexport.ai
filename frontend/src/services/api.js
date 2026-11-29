import axios from 'axios';
import { API_BASE_URL } from '../config';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  withCredentials: true, // Send httpOnly cookies with every request
  headers: {
    'Content-Type': 'application/json',
  },
});

// ─── Session Helpers ──────────────────────────────────────────────

/**
 * Decode JWT payload WITHOUT verifying signature (client-side only).
 * Used to proactively check token expiry before making a request.
 */
function _decodeJWTPayload(token) {
  try {
    const base64 = token.split('.')[1];
    if (!base64) return null;
    const json = atob(base64.replace(/-/g, '+').replace(/_/g, '/'));
    return JSON.parse(json);
  } catch {
    return null;
  }
}

/**
 * Returns true if the token is missing, malformed, or expires within
 * `bufferSeconds` seconds (default 60 s — refresh before actual expiry).
 */
function _isTokenExpiredOrSoon(token, bufferSeconds = 60) {
  if (!token) return true;
  const payload = _decodeJWTPayload(token);
  if (!payload?.exp) return true;
  const nowSec = Math.floor(Date.now() / 1000);
  return payload.exp - nowSec < bufferSeconds;
}

/** Emit a custom event so AuthContext / UI can react to session expiry. */
function _dispatchSessionExpired() {
  window.dispatchEvent(new CustomEvent('ne:session-expired'));
}

// ─── Token refresh state ──────────────────────────────────────────
let _proactiveRefreshPromise = null;

async function _proactiveRefresh() {
  if (_proactiveRefreshPromise) return _proactiveRefreshPromise;
  _proactiveRefreshPromise = (async () => {
    try {
      const refreshToken = localStorage.getItem('ne_refresh_token');
      if (!refreshToken) throw new Error('No refresh token');
      const res = await axios.post(
        `${API_BASE_URL}/api/auth/refresh`,
        { refresh_token: refreshToken },
        { withCredentials: true }
      );
      const { access_token, refresh_token } = res.data;
      localStorage.setItem('ne_access_token', access_token);
      if (refresh_token) localStorage.setItem('ne_refresh_token', refresh_token);
      return access_token;
    } catch {
      // Refresh token also expired — clear session
      localStorage.removeItem('ne_access_token');
      localStorage.removeItem('ne_refresh_token');
      localStorage.removeItem('ne_user');
      _dispatchSessionExpired();
      throw new Error('Session expired');
    } finally {
      _proactiveRefreshPromise = null;
    }
  })();
  return _proactiveRefreshPromise;
}

// --- Request Interceptor: Proactive token expiry check ---
api.interceptors.request.use(
  async (config) => {
    // Skip auth endpoints to avoid loops
    const isAuthEndpoint = [
      '/api/auth/login', '/api/auth/register',
      '/api/auth/refresh', '/api/auth/logout',
    ].some(path => config.url?.includes(path));

    if (!isAuthEndpoint) {
      const token = localStorage.getItem('ne_access_token');

      // Proactively refresh if token expires within 60 seconds
      if (token && _isTokenExpiredOrSoon(token, 60)) {
        try {
          const newToken = await _proactiveRefresh();
          config.headers.Authorization = `Bearer ${newToken}`;
          return config;
        } catch {
          // _proactiveRefresh already cleared tokens & dispatched event
          return config;
        }
      }

      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// --- Response Interceptor: Handle 401 and token refresh ---
let isRefreshing = false;
let failedQueue = [];

const processQueue = (error, token = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    // Skip refresh for auth endpoints to avoid infinite loops
    if (
      error.response?.status === 401 &&
      !originalRequest._retry &&
      !originalRequest.url?.includes('/api/auth/login') &&
      !originalRequest.url?.includes('/api/auth/register') &&
      !originalRequest.url?.includes('/api/auth/refresh')
    ) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then((token) => {
            originalRequest.headers.Authorization = `Bearer ${token}`;
            return api(originalRequest);
          })
          .catch((err) => Promise.reject(err));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const refreshToken = localStorage.getItem('ne_refresh_token');
        if (!refreshToken) {
          isRefreshing = false;
          return Promise.reject(error);
        }
        const res = await api.post('/api/auth/refresh', {
          refresh_token: refreshToken,
        });

        const newToken = res.data.access_token;
        localStorage.setItem('ne_access_token', newToken);
        localStorage.setItem('ne_refresh_token', res.data.refresh_token);

        processQueue(null, newToken);

        originalRequest.headers.Authorization = `Bearer ${newToken}`;
        return api(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError, null);
        // Clear tokens on refresh failure
        localStorage.removeItem('ne_access_token');
        localStorage.removeItem('ne_refresh_token');
        localStorage.removeItem('ne_user');
        // Notify app via event (AuthContext listens) instead of hard redirect
        _dispatchSessionExpired();
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

// --- AI Chatbot (RAG + All Modules) ---
export const sendChatMessage = (message, contextData = {}) =>
  api.post('/api/chatbot/send', { message, context_data: contextData });

// --- Export Readiness Simulator ---
export const simulateReadiness = (data) =>
  api.post('/api/simulator/readiness', data);

// --- Post-Export Problem Solver ---
export const solvePostExport = (data) =>
  api.post('/api/simulator/post-export-solve', data);

// --- Dry Run Simulator ---
export const simulateDryRun = (data) =>
  api.post('/api/simulator/dry-run', data);

// --- Nego Coach ---
export const analyzeNegotiation = (data) =>
  api.post('/api/simulator/nego-coach', data);

// --- Smart Export Calendar ---
export const getSmartCalendar = (data) =>
  api.post('/api/simulator/smart-calendar', data);

// --- Market Gap Analysis ---
export const analyzeMarketGap = (data) =>
  api.post('/api/market/gap-analysis', data);

// --- Packaging Compliance ---
export const checkPackaging = (data) =>
  api.post('/api/compliance/packaging-check', data);

// --- HS Code Optimizer ---
export const classifyHSCode = (data) =>
  api.post('/api/compliance/hs-code', data);

// --- Document Generator (Draft + PDF) ---
export const saveDocDraft = (body, docId = null) => {
  const params = docId ? `?doc_id=${docId}` : '';
  return api.post(`/api/docs/draft/save${params}`, body);
};

export const getDocDrafts = () =>
  api.get('/api/docs/draft/list');

export const getDocDraft = (docId) =>
  api.get(`/api/docs/draft/${docId}`);

export const deleteDocDraft = (docId) =>
  api.delete(`/api/docs/draft/${docId}`);

export const generateDocPDF = (docType, docId) =>
  api.post(`/api/docs/generate/${docType}?doc_id=${docId}`, {}, { responseType: 'blob' });

// --- Vision: foto produk & konsep kemasan ---
export const analyzeProductPhoto = (formData) =>
  api.post('/api/vision/analyze', formData, { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 120000 });

export const createPackagingConcept = (body) =>
  api.post('/api/vision/packaging-concept', body, { timeout: 180000 });

export const downloadPackagingConceptPDF = (conceptId) =>
  api.get(`/api/vision/packaging-concept/${conceptId}/pdf`, { responseType: 'blob' });

export const conceptImageUrl = (path) => `${API_BASE_URL}${path}`;

// --- Katalog publik, RFQ, Badge, Matchmaking ---
export const getCatalog = (params = {}) => api.get('/api/catalog', { params });
export const getCatalogItem = (id) => api.get(`/api/catalog/${id}`);
export const createRFQ = (body) => api.post('/api/rfq', body);
export const getMyRFQs = () => api.get('/api/rfq/mine');
export const getRFQInbox = () => api.get('/api/rfq/inbox');
export const getRFQ = (id) => api.get(`/api/rfq/${id}`);
export const postRFQMessage = (id, body) => api.post(`/api/rfq/${id}/messages`, { body });
export const createRFQDraft = (id) => api.post(`/api/rfq/${id}/ai-draft`, {}, { timeout: 120000 });
export const sendRFQDraft = (id, messageId, body) => api.post(`/api/rfq/${id}/messages/${messageId}/send`, { body });
export const updateRFQStatus = (id, status) => api.patch(`/api/rfq/${id}/status`, { status });
export const issueBadge = (body) => api.post('/api/badges/issue', body, { timeout: 120000 });
export const verifyBadge = (id) => api.get(`/api/badges/verify/${id}`);
export const badgeQrUrl = (id) => `${API_BASE_URL}/api/badges/${id}/qr.png`;
export const getMyProducts = () => api.get('/api/match/my-products');
export const getBuyersForProduct = (productId) => api.get('/api/match/buyers-for-product', { params: { product_id: productId } });
export const getProductsForBuyer = () => api.get('/api/match/products-for-buyer');

// --- Pembayaran langganan (Midtrans sandbox) & notifikasi WhatsApp ---
export const getPaymentConfig = () => api.get('/api/subscription/payment-config');
export const createCheckout = (tier) => api.post('/api/subscription/checkout', { tier });
export const getOrderStatus = (orderId) => api.get(`/api/subscription/order/${orderId}`);
export const getWhatsAppOptIn = () => api.get('/api/notifications/whatsapp');
export const setWhatsAppOptIn = (body) => api.put('/api/notifications/whatsapp', body);

export const getMarketOpportunity = (body) => api.post('/api/market/opportunity', body, { timeout: 120000 });

// --- Export Journey ---
export const createJourney = (body) => api.post('/api/journey', body);
export const getMyJourneys = () => api.get('/api/journey/mine');
export const getJourney = (id) => api.get(`/api/journey/${id}`);
export const updateJourney = (id, body) => api.patch(`/api/journey/${id}`, body);
export const updateJourneyStep = (id, stepKey, body) => api.patch(`/api/journey/${id}/steps/${stepKey}`, body);
export const getNextAction = (productName) => api.get('/api/journey/next-action', { params: productName ? { product_name: productName } : {} });

export const getEvalResults = () => api.get('/api/ai/transparency/eval');

// --- Export Agent (Server-Sent Events) ---
// axios tidak mendukung streaming di browser, jadi endpoint SSE memakai fetch,
// dengan token & refresh yang sama seperti interceptor di atas.
async function _freshAccessToken() {
  let token = localStorage.getItem('ne_access_token');
  if (token && _isTokenExpiredOrSoon(token, 60)) {
    try { token = await _proactiveRefresh(); } catch { token = null; }
  }
  return token;
}

/**
 * Jalankan Export Agent dan terima event live.
 * @param {object} body     {task, product?, destination?, quantity_kg?, owned_documents?}
 * @param {(evt: {event: string, data: object}) => void} onEvent
 * @param {AbortSignal} [signal]
 */
export async function runExportAgentStream(body, onEvent, signal) {
  const token = await _freshAccessToken();
  const res = await fetch(`${API_BASE_URL}/api/agent/run?stream=true`, {
    method: 'POST',
    credentials: 'include',
    signal,
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(body),
  });
  if (!res.ok || !res.body) {
    const err = new Error(res.status === 401 ? 'Silakan login terlebih dahulu.'
      : res.status === 429 ? 'Terlalu banyak permintaan. Coba lagi sebentar lagi.'
      : 'Agen gagal dijalankan.');
    err.status = res.status;
    throw err;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx;
    while ((idx = buffer.indexOf('\n\n')) !== -1) {
      const chunk = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      let event = 'message';
      let data = '';
      for (const line of chunk.split('\n')) {
        if (line.startsWith('event:')) event = line.slice(6).trim();
        else if (line.startsWith('data:')) data += line.slice(5).trim();
      }
      if (data) {
        try { onEvent({ event, data: JSON.parse(data) }); } catch { /* abaikan chunk rusak */ }
      }
    }
  }
}

export default api;
