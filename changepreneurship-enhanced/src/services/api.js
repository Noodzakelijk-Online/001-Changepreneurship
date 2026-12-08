/**
 * API Service for Changepreneurship Platform
 * Handles all backend communication with proper session token management
 */

import { normalizeRetryAfterSeconds } from '../utils/retryCooldown.js';

const RAW_BASE =
  typeof import.meta !== 'undefined' && import.meta.env?.VITE_API_BASE_URL
    ? import.meta.env.VITE_API_BASE_URL.trim()
    : '';
// If no explicit base provided, use relative /api so the Vite dev proxy (vite.config.js) can forward to backend.
const API_BASE_URL = RAW_BASE
  ? RAW_BASE.replace(/\/+$/, '')
  : '/api';

const SESSION_TOKEN_KEY =
  (typeof import.meta !== 'undefined' && import.meta.env?.VITE_SESSION_STORAGE_KEY) ||
  'changepreneurship_session_token';
// USER_DATA_KEY kept for migration cleanup only (reading from old localStorage)
const USER_DATA_KEY =
  (typeof import.meta !== 'undefined' && import.meta.env?.VITE_USER_STORAGE_KEY) ||
  'changepreneurship_user_data';
export const SESSION_INVALIDATED_EVENT = 'cp:session-invalidated';

// Use sessionStorage for the auth token (cleared on tab close; not readable
// across origins). userData is kept in memory only — never written to storage.
let _storage = null;
try { _storage = typeof window !== 'undefined' ? window.sessionStorage : null; } catch (_) {}

function disableTokenStorage() {
  const failedStorage = _storage;
  // Stay in memory mode for this module lifetime. Reattaching later could
  // restore a token whose replacement/removal failed. Remove only our key,
  // best effort; never clear unrelated storage or move tokens to localStorage.
  _storage = null;
  try { failedStorage?.removeItem(SESSION_TOKEN_KEY); } catch (_) {}
}

function readStoredToken(fallback = null) {
  if (!_storage) return fallback;
  try { return _storage.getItem(SESSION_TOKEN_KEY); } catch (_) {
    disableTokenStorage();
    return fallback;
  }
}

function writeStoredToken(token) {
  if (!_storage) return;
  try {
    if (token) _storage.setItem(SESSION_TOKEN_KEY, token);
    else _storage.removeItem(SESSION_TOKEN_KEY);
  } catch (_) {
    disableTokenStorage();
  }
}

function mergeRequestHeaders(defaultHeaders, callerHeaders) {
  const merged = { ...defaultHeaders };
  if (!callerHeaders) return merged;
  const entries = typeof callerHeaders.entries === 'function'
    ? callerHeaders.entries()
    : Array.isArray(callerHeaders)
      ? callerHeaders
      : Object.entries(callerHeaders);
  for (const [name, value] of entries) {
    const existingName = Object.keys(merged).find(
      current => current.toLowerCase() === String(name).toLowerCase(),
    );
    if (existingName) delete merged[existingName];
    merged[name] = value;
  }
  return merged;
}

class ApiService {
  constructor() {
    // Prefer sessionStorage; fall back to in-memory only if unavailable.
    // Also clear any legacy localStorage entry on startup.
    if (typeof window !== 'undefined') {
      // One-time migration: remove old localStorage token
      try { window.localStorage.removeItem(SESSION_TOKEN_KEY); } catch (_) {}
      try { window.localStorage.removeItem(USER_DATA_KEY); } catch (_) {}

      this.sessionToken = readStoredToken();
    } else {
      this.sessionToken = null;
    }
    this.sessionGeneration = 0;
    this.verificationSequence = 0;
    this.userData = null; // kept in memory only
    this.cache = new Map();
    this.inFlight = new Map();
  }

  captureSession() {
    this.syncSessionFromStorage();
    return {
      token: this.sessionToken,
      generation: this.sessionGeneration,
    };
  }

  isSessionCurrent(session) {
    if (!session) return false;
    this.syncSessionFromStorage();
    return (
      session.token === this.sessionToken
      && session.generation === this.sessionGeneration
    );
  }

  getHeaders(session = this.captureSession()) {
    const headers = { "Content-Type": "application/json" };
    if (session?.token)
      headers["Authorization"] = `Bearer ${session.token}`;
    return headers;
  }

  async handleResponse(response, requestSession = this.captureSession(), requestMethod = 'GET') {
    let data = null;
    let unreadableBody = false;
    const bodyless = [204, 205, 304].includes(response.status)
      || (typeof requestMethod === 'string' && requestMethod.toUpperCase() === 'HEAD');
    if (!bodyless) {
      try {
        data = await response.json();
      } catch {
        unreadableBody = true;
      }
    }

    // Flatten standard API responses that wrap payloads in a `data` property
    const resultData =
      data && typeof data === "object" && data !== null && "data" in data
        ? data.data
        : data;

    if (!this.isSessionCurrent(requestSession)) {
      return {
        success: false,
        stale: true,
        status: response.status,
      };
    }

    if (!response.ok) {
      const rawError = data && typeof data === "object"
        ? (data.error ?? data.message)
        : null;
      const nestedError = rawError && typeof rawError === "object"
        ? (rawError.error ?? rawError.message)
        : null;
      const error = typeof rawError === "string" && rawError.trim()
        ? rawError.trim()
        : typeof nestedError === "string" && nestedError.trim()
          ? nestedError.trim()
          : `HTTP ${response.status}: ${response.statusText}`;
      if (response.status === 401) {
        this.invalidateSession(error, requestSession);
      }
      const failure = {
        success: false,
        error,
        data: resultData,
        status: response.status,
      };
      if (response.status === 429) {
        const bodyRetryAfter = data && typeof data === 'object'
          ? data.retry_after_seconds
          : undefined;
        const nestedRetryAfter = resultData && typeof resultData === 'object'
          ? resultData.retry_after_seconds
          : undefined;
        const headerRetryAfter = response.headers?.get?.('Retry-After');
        return {
          ...failure,
          code: data?.code || 'RATE_LIMITED',
          retryAfterSeconds: normalizeRetryAfterSeconds(
            bodyRetryAfter ?? nestedRetryAfter ?? headerRetryAfter,
            60,
          ),
        };
      }
      // Metered work is blocked before cost is incurred when the usage balance
      // is insufficient; this is not a subscription upgrade path.
      if (response.status === 402) {
        return {
          ...failure,
          requiresCredits: true,
          billingUrl: '/billing',
        };
      }
      // Sprint 4: surface consent-gate rejections (e.g. AI_PROCESSING) so the UI
      // can offer to grant consent instead of a dead-end generic error.
      if (response.status === 403 && data && data.consent_required) {
        return {
          ...failure,
          consentRequired: data.consent_required,
        };
      }
      return failure;
    }
    if (unreadableBody) {
      // The server may already have committed a mutation. Do not acknowledge
      // unreadable JSON, claim rollback, retry, or expose parser/body details.
      return {
        success: false,
        status: response.status,
        code: 'INVALID_RESPONSE',
        outcomeUnconfirmed: true,
        error: 'The server response could not be confirmed. Check the result before retrying.',
      };
    }
    return { success: true, data: resultData };
  }

  clearCache() {
    this.cache.clear();
    this.inFlight.clear();
  }

  _setCacheEntry(cacheKey, data, etag = '') {
    this.cache.delete(cacheKey);
    this.cache.set(cacheKey, { data, etag: etag || '', timestamp: Date.now() });
    while (this.cache.size > 200) {
      const oldestKey = this.cache.keys().next().value;
      if (oldestKey === undefined) break;
      this.cache.delete(oldestKey);
    }
  }

  _revalidateInBackground(endpoint, cacheKey, requestSession, requestOptions, callerHeaders, existingEntry) {
    if (this.inFlight.has(cacheKey)) {
      return;
    }
    const headers = mergeRequestHeaders(
      this.getHeaders(requestSession),
      callerHeaders,
    );
    if (existingEntry?.etag) {
      headers['If-None-Match'] = existingEntry.etag;
    }
    const revalPromise = (async () => {
      try {
        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
          credentials: 'include',
          ...requestOptions,
          headers,
        });
        if (this.captureSession().generation !== requestSession.generation) {
          return existingEntry.data;
        }
        const responseEtag = typeof response?.headers?.get === 'function' ? response.headers.get('etag') || '' : '';
        if (response.status === 304 && existingEntry?.data) {
          this._setCacheEntry(cacheKey, existingEntry.data, responseEtag || existingEntry.etag);
          return existingEntry.data;
        }
        const result = await this.handleResponse(response, requestSession, requestOptions.method);
        if (result?.success) {
          this._setCacheEntry(cacheKey, result, responseEtag || existingEntry?.etag || '');
        }
        return result;
      } catch {
        return existingEntry.data;
      } finally {
        this.inFlight.delete(cacheKey);
      }
    })();
    this.inFlight.set(cacheKey, revalPromise);
  }

  peekCache(endpoint) {
    if (typeof endpoint !== 'string' || endpoint.startsWith('/auth/')) return null;
    const requestSession = this.captureSession();
    const cacheKey = `${requestSession.token || 'anon'}:${requestSession.generation}:${endpoint}`;
    if (this.cache.has(cacheKey)) {
      const entry = this.cache.get(cacheKey);
      if (Date.now() - entry.timestamp < 30000) {
        return entry.data;
      }
    }
    return null;
  }

  preload(endpoint, options = {}) {
    if (typeof endpoint !== 'string' || endpoint.startsWith('/auth/')) return Promise.resolve(null);
    return this.request(endpoint, options).catch(() => null);
  }

  async request(endpoint, options = {}) {
    const requestSession = this.captureSession();
    const { headers: callerHeaders, skipCache = false, ...requestOptions } = options;
    const method = String(requestOptions.method || 'GET').toUpperCase();
    const isGet = method === 'GET';
    const isAuthEndpoint = typeof endpoint === 'string' && endpoint.startsWith('/auth/');
    const canCache = isGet && !requestOptions.body && !skipCache && requestOptions.cache !== 'no-store' && !isAuthEndpoint;
    const canDedupe = canCache && !requestOptions.signal;

    const cacheKey = canCache ? `${requestSession.token || 'anon'}:${requestSession.generation}:${endpoint}` : null;
    let staleEntry = null;

    if (canCache && this.cache.has(cacheKey)) {
      const entry = this.cache.get(cacheKey);
      const age = Date.now() - entry.timestamp;
      if (age < 15000) {
        return entry.data;
      }
      if (age < 60000) {
        if (canDedupe) {
          this._revalidateInBackground(endpoint, cacheKey, requestSession, requestOptions, callerHeaders, entry);
        }
        return entry.data;
      }
      staleEntry = entry;
      this.cache.delete(cacheKey);
    }

    if (canDedupe && this.inFlight.has(cacheKey)) {
      return this.inFlight.get(cacheKey);
    }

    const execute = async () => {
      try {
        const headers = mergeRequestHeaders(
          this.getHeaders(requestSession),
          callerHeaders,
        );
        if (staleEntry?.etag) {
          headers['If-None-Match'] = staleEntry.etag;
        }
        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
          credentials: 'include',
          ...requestOptions,
          headers,
        });
        const responseEtag = typeof response?.headers?.get === 'function' ? response.headers.get('etag') || '' : '';
        if (canCache && response.status === 304 && staleEntry?.data) {
          this._setCacheEntry(cacheKey, staleEntry.data, responseEtag || staleEntry.etag);
          return staleEntry.data;
        }
        const result = await this.handleResponse(response, requestSession, requestOptions.method);
        if (canCache && result.success) {
          this._setCacheEntry(cacheKey, result, responseEtag);
        }
        return result;
      } catch (error) {
        return { success: false, error: error.message };
      } finally {
        if (canDedupe) {
          this.inFlight.delete(cacheKey);
        }
      }
    };

    if (canDedupe) {
      const promise = execute();
      this.inFlight.set(cacheKey, promise);
      return promise;
    }

    // Mutations invalidate cached GET data
    if (!isGet) {
      this.cache.clear();
    }

    return execute();
  }

  setSession(sessionToken, userData, expiresAt) {
    this.cache.clear();
    this.inFlight.clear();
    if (!sessionToken) {
      this.clearSession();
      return;
    }
    if (sessionToken !== this.sessionToken) {
      this.sessionGeneration += 1;
    }
    this.sessionToken = sessionToken;
    this.userData = userData ? { ...userData, expiresAt } : null;
    writeStoredToken(sessionToken);
  }

  clearSession() {
    this.cache.clear();
    this.inFlight.clear();
    const storedToken = readStoredToken(this.sessionToken);
    if (this.sessionToken !== null || storedToken !== null) {
      this.sessionGeneration += 1;
    }
    this.sessionToken = null;
    this.userData = null;
    writeStoredToken(null);
  }

  invalidateSession(
    reason = 'Session is no longer valid',
    requestSession = this.captureSession(),
  ) {
    if (!this.isSessionCurrent(requestSession)) return false;
    this.cache.clear();
    this.inFlight.clear();
    const hadSession = Boolean(this.sessionToken);
    this.clearSession();
    if (
      hadSession
      && typeof window !== 'undefined'
      && typeof window.dispatchEvent === 'function'
    ) {
      const detail = { reason, status: 401 };
      const event = typeof CustomEvent === 'function'
        ? new CustomEvent(SESSION_INVALIDATED_EVENT, { detail })
        : { type: SESSION_INVALIDATED_EVENT, detail };
      window.dispatchEvent(event);
    }
    return hadSession;
  }

  syncSessionFromStorage() {
    const storedToken = readStoredToken(this.sessionToken);
    if (storedToken !== this.sessionToken) {
      this.sessionToken = storedToken;
      this.userData = null;
      this.sessionGeneration += 1;
    }
    return this.sessionToken;
  }

  getUserData() {
    // userData is in-memory only; return current value
    return this.userData;
  }

  isSessionExpired() {
    // If no token at all → expired
    if (!this.sessionToken) return true;
    // If token exists but no expiry stored → optimistically assume valid
    if (!this.userData || !this.userData.expiresAt) return false;
    return Date.now() >= new Date(this.userData.expiresAt).getTime();
  }

  isAuthenticated() {
    this.syncSessionFromStorage();
    return !!(this.sessionToken && !this.isSessionExpired());
  }

  acceptAuthenticationResponse(result, initiatingSession) {
    if (result.success && result.data?.session_token) {
      if (!this.isSessionCurrent(initiatingSession)) return { success: false, stale: true };
      this.setSession(result.data.session_token, result.data.user, result.data.expires_at);
      // Local provenance for consumers after their own await. Never persisted
      // or sent to the server; returned auth data already contains this token.
      return { ...result, authSession: Object.freeze(this.captureSession()) };
    }
    return result;
  }

  async register(userData) {
    const initiatingSession = this.captureSession();
    const result = await this.request('/auth/register', {
      method: 'POST',
      body: JSON.stringify(userData),
    });
    return this.acceptAuthenticationResponse(result, initiatingSession);
  }

  async login(credentials) {
    const initiatingSession = this.captureSession();
    const result = await this.request('/auth/login', {
      method: 'POST',
      body: JSON.stringify(credentials),
    });
    return this.acceptAuthenticationResponse(result, initiatingSession);
  }

  async logout() {
    const logoutSession = this.captureSession();
    try {
      await this.request('/auth/logout', { method: 'POST' });
    } catch {
      // ignore network errors during logout
    } finally {
      // A delayed logout belongs only to the session that initiated it.
      // Token + generation also protects a cleared/recreated identical token.
      if (this.isSessionCurrent(logoutSession)) this.clearSession();
    }
    return { message: "Logout successful" };
  }

  async verifySession() {
    const verificationSequence = ++this.verificationSequence;
    const verificationSession = this.captureSession();
    if (!verificationSession.token)
      return { success: false, error: "No authentication token", status: 401 };
    if (this.isSessionExpired()) {
      if (!this.invalidateSession("Session expired", verificationSession)) {
        return { success: false, stale: true };
      }
      return { success: false, error: "Session expired", status: 401 };
    }
    const result = await this.request('/auth/verify');
    // Same-token retries also have an order: an older result cannot replace
    // a newer verification's profile or availability outcome. Current-token
    // 401 invalidation still runs in the common response handler.
    if (verificationSequence !== this.verificationSequence) return { success: false, stale: true };
    if (result.success && result.data?.user) {
      if (!this.isSessionCurrent(verificationSession)) return { success: false, stale: true };
      this.setSession(
        verificationSession.token,
        result.data.user,
        result.data?.session?.expires_at
          || result.data?.session?.expiresAt
          || this.userData?.expiresAt
      );
    }
    return result;
  }

  async getProfile() {
    const requestSession = this.captureSession();
    const res = await fetch(`${API_BASE_URL}/auth/profile`, {
      method: "GET",
      headers: this.getHeaders(requestSession),
    });

    if (res.status === 404) {
      if (!this.isSessionCurrent(requestSession)) return { success: false, stale: true, status: 404 };
      return { success: true, data: { user: null, profile: null } };
    }

    return this.handleResponse(res, requestSession);
  }

  // ==================== ASSESSMENT METHODS ====================

  async getAssessmentPhases() {
    return this.request('/assessment/phases');
  }

  async startAssessmentPhase(phaseId) {
    return this.request(`/assessment/start/${phaseId}`, { method: 'POST' });
  }

  async saveAssessmentResponse(assessmentId, responseData) {
    return this.request(`/assessment/${assessmentId}/response`, {
      method: 'POST',
      body: JSON.stringify(responseData),
    });
  }

  async updateAssessmentProgress(assessmentId, progressPercentage, isCompleted = false, assessmentData = null) {
    const body = { progress_percentage: progressPercentage };
    if (isCompleted) body.is_completed = true;
    if (assessmentData) body.assessment_data = assessmentData;
    return this.request(`/assessment/${assessmentId}/progress`, {
      method: 'PUT',
      body: JSON.stringify(body),
    });
  }

  async getAssessmentResponses(assessmentId) {
    return this.request(`/assessment/${assessmentId}/responses`);
  }

  async updateEntrepreneurProfile(profileData) {
    return this.request('/assessment/profile/update', {
      method: 'PUT',
      body: JSON.stringify(profileData),
    });
  }

  // ==================== ANALYTICS METHODS ====================

  /**
   * Get dashboard overview
   * @returns {Promise<Object>} Dashboard data
   */
  async getDashboardOverview() {
    return this.request('/analytics/dashboard/overview');
  }

  /**
   * Get progress history
   * @param {number} days - Number of days to retrieve
   * @returns {Promise<Object>} Progress history data
   */
  async getProgressHistory(days = 30) {
    return this.request(`/analytics/dashboard/progress-history?days=${days}`);
  }

  /**
   * Get entrepreneur profile analytics
   * @returns {Promise<Object>} Profile analytics data
   */
  async getEntrepreneurProfileAnalytics() {
    return this.request('/analytics/dashboard/entrepreneur-profile');
  }

  // ==================== DATA IMPORT METHODS ====================

  /**
   * Upload and parse resume file
   * @param {File} file - Resume file uploaded by user
   * @returns {Promise<Object>} Parsed resume data
   */
  async uploadResume(file) {
    try {
      const formData = new FormData();
      if (file) formData.append('file', file);
      const requestSession = this.captureSession();
      const headers = requestSession.token
        ? { Authorization: `Bearer ${requestSession.token}` }
        : {};
      const res = await fetch(`${API_BASE_URL}/data/import/resume`, {
        method: 'POST',
        headers,
        body: formData,
      });
      return this.handleResponse(res, requestSession);
    } catch (error) {
      return { success: false, error: error.message };
    }
  }

  // ==================== UTILITY METHODS ====================

  /**
   * Get current user data
   * @returns {Object|null} Current user data
   */
  getCurrentUser() {
    return this.userData;
  }

  /**
   * Get current session token
   * @returns {string|null} Current session token
   */
  getSessionToken() {
    return this.captureSession().token;
  }

  /**
   * Get API base URL
   * @returns {string} API base URL
   */
  getApiBaseUrl() {
    return API_BASE_URL;
  }

  // ==================== AI INSIGHTS REPORT ====================

  /**
   * Get the full AI-powered Entrepreneur + Venture insights report.
   * The backend calls Groq (llama-3.3-70b-versatile) in JSON mode, so every
   * score, insight, sweet-spot and risk-zone is AI-reasoned.
   *
   * @param {boolean} refresh - Force AI regeneration (bypass Redis cache)
   * @returns {Promise<{success: boolean, report: Object}>}
   */
  async getInsightsReport(refresh = false, approvalToken = null) {
    const requestSession = this.captureSession();
    const body = { refresh };
    if (approvalToken) {
      body.approved = true;
      body.approval_token = approvalToken;
    }
    const res = await fetch(`${API_BASE_URL}/ai/insights-report`, {
      method: 'POST',
      headers: this.getHeaders(requestSession),
      body: JSON.stringify(body),
    });
    return this.handleResponse(res, requestSession);
  }

  /**
   * Get a brief AI-powered summary for a single completed assessment phase.
   * Called immediately after phase completion.
   *
   * @param {string} phaseId - e.g. 'self_discovery'
   * @returns {Promise<{success: boolean, data: {success: boolean, summary: Object}}>}
   */
  async getPhaseAISummary(phaseId) {
    const requestSession = this.captureSession();
    const res = await fetch(`${API_BASE_URL}/ai/phase-summary`, {
      method: 'POST',
      headers: this.getHeaders(requestSession),
      body: JSON.stringify({ phase_id: phaseId }),
    });
    return this.handleResponse(res, requestSession);
  }

  /**
   * Evaluate routing decision for the current user (PathDecisionEngine Layer 1).
   * Called after each phase completes so the user sees where the platform routes them next.
   *
   * @param {Object} responses  - flat key→value map of all current responses
   * @param {number} currentPhase - current phase number (1-7)
   * @returns {Promise<Object>} RoutingDecision with category, next_action, reroute_message, etc.
   */
  async evaluateRouting(responses = {}, currentPhase = 1) {
    return this.request('/routing/evaluate', {
      method: 'POST',
      body: JSON.stringify({ responses, current_phase: currentPhase }),
    });
  }

  /**
   * Check if API is available
   * @returns {Promise<boolean>} True if API is available
   */
  async checkApiHealth() {
    try {
      const response = await fetch(`${API_BASE_URL}/health`, {
        method: "GET",
        headers: { "Content-Type": "application/json" },
      });
      return response.ok;
    } catch (error) {
      console.warn("API health check failed:", error.message);
      return false;
    }
  }

  // ── Shorthand HTTP helpers ──────────────────────────────────────────────────
  async get(endpoint, options = {}) {
    return this.request(endpoint, { ...options, method: 'GET' });
  }

  async post(endpoint, body, options = {}) {
    return this.request(endpoint, {
      ...options,
      method: 'POST',
      body: JSON.stringify(body),
    });
  }

  async patch(endpoint, body, options = {}) {
    return this.request(endpoint, {
      ...options,
      method: 'PATCH',
      body: JSON.stringify(body),
    });
  }

  async put(endpoint, body) {
    return this.request(endpoint, { method: 'PUT', body: JSON.stringify(body) });
  }

  async delete(endpoint) {
    return this.request(endpoint, { method: 'DELETE' });
  }

  async getVentureTree(ventureId = null) {
    if (ventureId) {
      return this.get(`/v1/venture/tree?venture_id=${encodeURIComponent(ventureId)}`, { skipCache: true });
    }
    return this.get('/v1/venture/tree', { skipCache: true });
  }

  async getOnlineBlueprintSteps(ventureId = null) {
    if (ventureId) {
      return this.get(`/v1/venture/blueprint/steps?venture_id=${encodeURIComponent(ventureId)}`, { skipCache: true });
    }
    return this.get('/v1/venture/blueprint/steps', { skipCache: true });
  }

  async getOnlineBlueprintChapters() {
    return this.get('/v1/venture/blueprint/chapters', { skipCache: true });
  }

  async getOnlineBlueprintChapter(chapterRef) {
    return this.get(`/v1/venture/blueprint/chapters/${encodeURIComponent(chapterRef)}`, {
      skipCache: true,
    });
  }

  async updateVentureTreeContext(payload) {
    return this.post('/v1/venture/tree/profile-context', payload);
  }

  async getVenturePlaybook(nodeId) {
    return this.get(`/v1/venture/playbook/${encodeURIComponent(nodeId)}`);
  }

  async getKnowledgeGraphContext(ventureId = null) {
    if (ventureId) {
      return this.get(`/v1/knowledge-graph/context?venture_id=${encodeURIComponent(ventureId)}`, { skipCache: true });
    }
    return this.get('/v1/knowledge-graph/context', { skipCache: true });
  }

  async getKnowledgeGraphNode(nodeId, ventureId = null) {
    const encodedNodeId = encodeURIComponent(nodeId);
    if (ventureId) {
      return this.get(`/v1/knowledge-graph/node/${encodedNodeId}?venture_id=${encodeURIComponent(ventureId)}`, { skipCache: true });
    }
    return this.get(`/v1/knowledge-graph/node/${encodedNodeId}`, { skipCache: true });
  }

  async previewKnowledgeGraphImpact(payload) {
    return this.post('/v1/knowledge-graph/impact-preview', payload);
  }

  async acknowledgeStaleNode(nodeId, ventureId = null) {
    return this.post('/v1/knowledge-graph/acknowledge-stale', {
      node_id: nodeId,
      ...(ventureId ? { venture_id: ventureId } : {}),
    });
  }

  async coachAssessmentAnswer(payload) {
    return this.post('/v1/assessment/answer-coach', payload);
  }

  async getStep0FounderFit(ventureId = null) {
    if (ventureId) {
      return this.get(`/v1/step0/founder-fit?venture_id=${encodeURIComponent(ventureId)}`, { skipCache: true });
    }
    return this.get('/v1/step0/founder-fit', { skipCache: true });
  }

  async saveStep0FounderFit(payload) {
    return this.post('/v1/step0/founder-fit', payload);
  }
}

// Create and export a singleton instance
const apiService = new ApiService();

export default apiService;
