import assert from 'node:assert/strict';
import test from 'node:test';

const TOKEN_KEY = 'changepreneurship_session_token';
class ControlledStorage {
  constructor(token = 'old-session') {
    this.values = new Map(token ? [[TOKEN_KEY, token]] : []);
    this.failures = new Set();
  }
  getItem(key) {
    if (this.failures.has('read')) throw new DOMException('Synthetic denial', 'SecurityError');
    return this.values.get(key) ?? null;
  }
  setItem(key, value) {
    if (this.failures.has('write')) throw new DOMException('Synthetic full storage', 'QuotaExceededError');
    this.values.set(key, String(value));
  }
  removeItem(key) {
    if (this.failures.has('remove')) throw new DOMException('Synthetic denial', 'SecurityError');
    this.values.delete(key);
  }
}

async function fixture(t, { getterDenied = false, localGetterDenied = false, missing = false, failures = [] } = {}) {
  const originalWindow = globalThis.window;
  const originalFetch = globalThis.fetch;
  const storage = new ControlledStorage();
  for (const failure of failures) storage.failures.add(failure);
  const events = [];
  let localWrites = 0;
  globalThis.window = {
    localStorage: { removeItem() {}, setItem() { localWrites += 1; } },
    dispatchEvent: event => { events.push(event); return true; },
  };
  if (localGetterDenied) Object.defineProperty(globalThis.window, 'localStorage', {
    get() { throw new DOMException('Synthetic legacy storage denial', 'SecurityError'); },
  });
  if (!missing) Object.defineProperty(globalThis.window, 'sessionStorage', {
    get() {
      if (getterDenied) throw new DOMException('Synthetic denial', 'SecurityError');
      return storage;
    },
  });
  t.after(() => {
    globalThis.window = originalWindow;
    globalThis.fetch = originalFetch;
    assert.equal(localWrites, 0, 'never move authentication into localStorage');
  });
  const { default: api } = await import(`../api.js?storage-fallback=${crypto.randomUUID()}`);
  return { api, storage, events };
}

for (const [name, options] of [
  ['denied property getter', { getterDenied: true }],
  ['both denied storage properties', { getterDenied: true, localGetterDenied: true }],
  ['denied initial read', { failures: ['read'] }],
  ['missing session storage', { missing: true }],
]) {
  test(`API imports and uses memory with ${name}`, async t => {
    const { api } = await fixture(t, options);
    assert.equal(api.getSessionToken(), null);
    api.setSession('memory-session', { id: 2 }, '2030-01-01T00:00:00Z');
    assert.equal(api.getSessionToken(), 'memory-session');
    assert.equal(api.getUserData().id, 2);
    assert.equal(api.isAuthenticated(), true);
    api.clearSession();
    assert.equal(api.getSessionToken(), null);
    assert.equal(api.getUserData(), null);
  });
}

test('a rejected write preserves the new memory session and removes the old persisted token', async t => {
  const { api, storage } = await fixture(t);
  storage.failures.add('write');
  storage.values.set('unrelated-preference', 'keep');
  api.setSession('new-session', { id: 2 }, '2030-01-01T00:00:00Z');
  assert.equal(api.getSessionToken(), 'new-session');
  assert.equal(api.getUserData().id, 2);
  assert.equal(storage.values.has(TOKEN_KEY), false);
  assert.equal(storage.values.get('unrelated-preference'), 'keep');
  const session = api.captureSession();
  storage.failures.clear();
  storage.values.set(TOKEN_KEY, 'old-session');
  assert.equal(api.isSessionCurrent(session), true);
  assert.equal(api.getSessionToken(), 'new-session', 'do not reattach failed storage later');
});

test('failed token replacement and cleanup never restore persisted credentials in this instance', async t => {
  const { api, storage } = await fixture(t);
  storage.failures.add('write');
  storage.failures.add('remove');
  api.setSession('new-session', { id: 2 }, '2030-01-01T00:00:00Z');
  assert.equal(storage.values.get(TOKEN_KEY), 'old-session', 'denied cleanup cannot guarantee erasure');
  assert.equal(api.getSessionToken(), 'new-session');
  api.clearSession();
  storage.failures.clear();
  assert.equal(api.getSessionToken(), null);
});

for (const sameToken of [false, true]) {
  test(`stale 401 stays inert in memory fallback with same-token replacement=${sameToken}`, async t => {
    const { api, storage, events } = await fixture(t);
    storage.failures.add('write');
    api.setSession('memory-session', { id: 1 }, '2030-01-01T00:00:00Z');
    const old = api.captureSession();
    if (sameToken) api.clearSession();
    const token = sameToken ? 'memory-session' : 'replacement-session';
    api.setSession(token, { id: 2 }, '2030-01-01T00:00:00Z');
    const result = await api.handleResponse({
      ok: false, status: 401, statusText: 'Unauthorized', json: async () => ({}),
    }, old);
    assert.equal(result.stale, true);
    assert.equal(api.getSessionToken(), token);
    assert.equal(api.getUserData().id, 2);
    assert.deepEqual(events, []);
  });
}

test('a runtime read failure preserves current memory identity and generation', async t => {
  const { api, storage } = await fixture(t);
  api.setSession('current-session', { id: 2 }, '2030-01-01T00:00:00Z');
  const session = api.captureSession();
  storage.failures.add('read');
  assert.equal(api.isSessionCurrent(session), true);
  assert.equal(api.getSessionToken(), 'current-session');
  assert.equal(api.getUserData().id, 2);
  storage.failures.clear();
  storage.values.set(TOKEN_KEY, 'old-session');
  assert.equal(api.isSessionCurrent(session), true);
});

for (const failure of ['read', 'remove']) {
  test(`logout remains cleared after a ${failure} failure and storage recovery`, async t => {
    const { api, storage } = await fixture(t);
    const session = api.captureSession();
    storage.failures.add(failure);
    api.clearSession();
    assert.equal(api.getSessionToken(), null);
    assert.equal(api.getUserData(), null);
    storage.failures.clear();
    storage.values.set(TOKEN_KEY, 'old-session');
    assert.equal(api.getSessionToken(), null);
    assert.equal(api.isAuthenticated(), false);
    assert.equal(api.isSessionCurrent(session), false);
  });
}

test('an authoritative 401 still invalidates memory state when storage removal is denied', async t => {
  const { api, storage, events } = await fixture(t);
  storage.failures.add('remove');
  const result = await api.handleResponse({
    ok: false, status: 401, statusText: 'Unauthorized',
    json: async () => ({ error: 'Session revoked' }),
  }, api.captureSession());
  assert.equal(result.status, 401);
  assert.equal(api.getSessionToken(), null);
  assert.equal(events.length, 1);
  assert.equal(events[0].type, 'cp:session-invalidated');
});

test('clearing a memory-only session never retains user metadata', async t => {
  const { api } = await fixture(t, { missing: true });
  api.setSession('memory-session', { id: 2 }, '2030-01-01T00:00:00Z');
  api.setSession(null, { id: 99 }, '2030-01-01T00:00:00Z');
  assert.equal(api.getSessionToken(), null);
  assert.equal(api.getUserData(), null);
});

test('login and subsequent authenticated requests work after a storage write failure', async t => {
  const { api, storage } = await fixture(t);
  storage.failures.add('write');
  globalThis.fetch = async () => ({
    ok: true, status: 200, json: async () => ({
      session_token: 'new-session', user: { id: 2 }, expires_at: '2030-01-01T00:00:00Z',
    }),
  });
  assert.equal((await api.login({ username: 'synthetic', password: 'synthetic' })).success, true);
  let authorization;
  globalThis.fetch = async (_url, options) => {
    authorization = options.headers.Authorization;
    return { ok: true, status: 200, json: async () => ({ owner: 2 }) };
  };
  assert.equal((await api.get('/controlled-resource')).success, true);
  assert.equal(authorization, 'Bearer new-session');
});
