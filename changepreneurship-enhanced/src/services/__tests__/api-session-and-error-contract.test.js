import assert from 'node:assert/strict';
import test from 'node:test';

class MemoryStorage {
  constructor(entries = []) {
    this.values = new Map(entries);
  }

  getItem(key) {
    return this.values.get(key) ?? null;
  }

  setItem(key, value) {
    this.values.set(key, String(value));
  }

  removeItem(key) {
    this.values.delete(key);
  }
}

test('API import does not auto-verify and transient verification failures preserve the session', async (t) => {
  const originalWindow = globalThis.window;
  const originalFetch = globalThis.fetch;
  const tokenKey = 'changepreneurship_session_token';
  const sessionStorage = new MemoryStorage([[tokenKey, 'valid-session-token']]);
  const requests = [];
  const events = [];

  globalThis.window = {
    localStorage: new MemoryStorage(),
    sessionStorage,
    dispatchEvent: event => {
      events.push(event);
      return true;
    },
  };
  globalThis.fetch = async (url, options) => {
    requests.push({ url, options });
    return {
      ok: false,
      status: 503,
      statusText: 'Service Unavailable',
      json: async () => ({
        error: 'Verification temporarily unavailable',
      }),
    };
  };
  t.after(() => {
    globalThis.window = originalWindow;
    globalThis.fetch = originalFetch;
  });

  const { default: apiService } = await import(`../api.js?session-test=${Date.now()}`);

  assert.equal(requests.length, 0);
  assert.equal(apiService.getSessionToken(), 'valid-session-token');

  const result = await apiService.verifySession();

  assert.equal(requests.length, 1);
  assert.equal(result.success, false);
  assert.equal(result.status, 503);
  assert.deepEqual(result.data, { error: 'Verification temporarily unavailable' });
  assert.equal(apiService.getSessionToken(), 'valid-session-token');
  assert.equal(sessionStorage.getItem(tokenKey), 'valid-session-token');

  const integrationFailure = await apiService.handleResponse({
    ok: false,
    status: 503,
    statusText: 'Service Unavailable',
    json: async () => ({
      error: 'Mentor integration unavailable',
      integration_available: false,
    }),
  });

  assert.equal(integrationFailure.success, false);
  assert.equal(integrationFailure.error, 'Mentor integration unavailable');
  assert.equal(integrationFailure.status, 503);
  assert.deepEqual(integrationFailure.data, {
    error: 'Mentor integration unavailable',
    integration_available: false,
  });

  const nestedFailure = await apiService.handleResponse({
    ok: false,
    status: 503,
    statusText: 'Service Unavailable',
    json: async () => ({
      error: { error: 'Consent service unavailable' },
    }),
  });

  assert.equal(nestedFailure.error, 'Consent service unavailable');
  assert.deepEqual(nestedFailure.data, {
    error: { error: 'Consent service unavailable' },
  });

  const unauthorized = await apiService.handleResponse({
    ok: false,
    status: 401,
    statusText: 'Unauthorized',
    json: async () => ({ error: 'Session revoked' }),
  });

  assert.equal(unauthorized.status, 401);
  assert.equal(apiService.getSessionToken(), null);
  assert.equal(sessionStorage.getItem(tokenKey), null);
  assert.equal(events.length, 1);
  assert.equal(events[0].type, 'cp:session-invalidated');
  assert.deepEqual(events[0].detail, { reason: 'Session revoked', status: 401 });
});

test('successful verification preserves the authoritative session expiry when provided', async (t) => {
  const originalWindow = globalThis.window;
  const originalFetch = globalThis.fetch;
  const tokenKey = 'changepreneurship_session_token';
  const sessionStorage = new MemoryStorage([[tokenKey, 'verify-token']]);
  const expiresAt = '2030-01-02T03:04:05+00:00';

  globalThis.window = {
    localStorage: new MemoryStorage(),
    sessionStorage,
    dispatchEvent: () => true,
  };
  globalThis.fetch = async () => ({
    ok: true,
    status: 200,
    statusText: 'OK',
    json: async () => ({
      valid: true,
      user: { id: 42, username: 'founder' },
      session: { expires_at: expiresAt },
    }),
  });
  t.after(() => {
    globalThis.window = originalWindow;
    globalThis.fetch = originalFetch;
  });

  const { default: apiService } = await import(`../api.js?expiry-test=${Date.now()}`);
  const result = await apiService.verifySession();

  assert.equal(result.success, true);
  assert.equal(apiService.getUserData().expiresAt, expiresAt);
});

test('a stale 401 cannot invalidate a replacement session', async (t) => {
  const originalWindow = globalThis.window;
  const originalFetch = globalThis.fetch;
  const tokenKey = 'changepreneurship_session_token';
  const sessionStorage = new MemoryStorage([[tokenKey, 'session-a']]);
  const events = [];
  let resolveFetch;

  globalThis.window = {
    localStorage: new MemoryStorage(),
    sessionStorage,
    dispatchEvent: event => {
      events.push(event);
      return true;
    },
  };
  globalThis.fetch = () => new Promise(resolve => {
    resolveFetch = resolve;
  });
  t.after(() => {
    globalThis.window = originalWindow;
    globalThis.fetch = originalFetch;
  });

  const { default: apiService } = await import(`../api.js?stale-401=${Date.now()}`);
  const staleRequest = apiService.get('/slow-owner-a-resource');
  await new Promise(resolve => setImmediate(resolve));

  apiService.setSession(
    'session-b',
    { id: 2, username: 'owner-b' },
    '2030-01-02T03:04:05+00:00',
  );
  resolveFetch({
    ok: false,
    status: 401,
    statusText: 'Unauthorized',
    json: async () => ({ error: 'Owner A session expired' }),
  });

  const staleResult = await staleRequest;

  assert.equal(staleResult.status, 401);
  assert.equal(apiService.getSessionToken(), 'session-b');
  assert.equal(sessionStorage.getItem(tokenKey), 'session-b');
  assert.equal(events.length, 0);

  await apiService.handleResponse({
    ok: false,
    status: 401,
    statusText: 'Unauthorized',
    json: async () => ({ error: 'Owner B session expired' }),
  }, apiService.captureSession());

  assert.equal(apiService.getSessionToken(), null);
  assert.equal(events.length, 1);
  assert.deepEqual(events[0].detail, {
    reason: 'Owner B session expired',
    status: 401,
  });
});

test('GET, POST, and PATCH shorthand methods forward an AbortSignal', async (t) => {
  const originalWindow = globalThis.window;
  const originalFetch = globalThis.fetch;
  const requests = [];

  globalThis.window = {
    localStorage: new MemoryStorage(),
    sessionStorage: new MemoryStorage(),
    dispatchEvent: () => true,
  };
  globalThis.fetch = async (url, options) => {
    requests.push({ url, options });
    return {
      ok: true,
      status: 200,
      statusText: 'OK',
      json: async () => ({}),
    };
  };
  t.after(() => {
    globalThis.window = originalWindow;
    globalThis.fetch = originalFetch;
  });

  const { default: apiService } = await import(`../api.js?abort-signal=${Date.now()}`);
  const controller = new AbortController();

  await apiService.get('/read', { signal: controller.signal });
  await apiService.post('/create', { value: 1 }, { signal: controller.signal });
  await apiService.patch('/update', { value: 2 }, { signal: controller.signal });

  assert.equal(requests.length, 3);
  assert.deepEqual(
    requests.map(({ options }) => options.method),
    ['GET', 'POST', 'PATCH'],
  );
  for (const { options } of requests) {
    assert.strictEqual(options.signal, controller.signal);
  }
  assert.equal(requests[1].options.body, JSON.stringify({ value: 1 }));
  assert.equal(requests[2].options.body, JSON.stringify({ value: 2 }));
});
