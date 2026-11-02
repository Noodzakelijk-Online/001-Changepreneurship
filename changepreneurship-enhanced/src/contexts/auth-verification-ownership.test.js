import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { resolveSessionVerification } from './authSessionState.js';

const source = readFileSync(new URL('./AuthContext.jsx', import.meta.url), 'utf8');
const EXPIRY = '2030-01-01T00:00:00Z';
const user = id => ({ id, username: `synthetic-${id}` });

async function fixture(t) {
  const originalWindow = globalThis.window;
  const originalFetch = globalThis.fetch;
  const values = new Map([['changepreneurship_session_token', 'session-a']]);
  const requests = [];
  const listeners = new Map();
  globalThis.window = {
    sessionStorage: {
      getItem: key => values.get(key) ?? null,
      setItem: (key, value) => values.set(key, String(value)),
      removeItem: key => values.delete(key),
    },
    localStorage: { removeItem() {} },
    dispatchEvent(event) { listeners.get(event.type)?.(); return true; },
  };
  globalThis.fetch = (url, options) => new Promise((resolve, reject) => requests.push({ url, options, resolve, reject }));
  t.after(() => { globalThis.window = originalWindow; globalThis.fetch = originalFetch; });
  const { default: api } = await import(`../services/api.js?verification=${crypto.randomUUID()}`);
  const state = { user: null, isAuthenticated: false, isLoading: true, sessionVerificationError: false };
  const mutations = [];
  const verificationSequence = { current: 0 };
  const setters = ['user', 'isAuthenticated', 'isLoading', 'sessionVerificationError'].map(key => value => {
    state[key] = value;
    mutations.push([key, value]);
  });
  const instantiate = (body, parameter = '') => new Function('apiService', 'verificationSequence',
    'resolveSessionVerification', 'rotateDeletionSessionGeneration',
    'setUser', 'setIsAuthenticated', 'setIsLoading', 'setSessionVerificationError',
    `return async (${parameter}) => {${body}};`)(api, verificationSequence,
    resolveSessionVerification, () => {}, ...setters);
  const verifyBody = source.match(/const verifyStoredSession = useCallback\(async \(\) => \{([\s\S]*?)\n {2}\}, \[\]\);/)?.[1];
  assert.ok(verifyBody, 'execute the actual verification callback');
  const verification = instantiate(verifyBody);
  const callback = (name, parameter = '') => {
    const body = source.match(new RegExp(`const ${name} = async \\(${parameter}\\) => \\{([\\s\\S]*?)\\n  \\};`))?.[1];
    assert.ok(body);
    return instantiate(body, parameter);
  };
  const invalidateBody = source.match(/const handleSessionInvalidated = \(\) => \{([\s\S]*?)\n {4}\};/)?.[1];
  assert.ok(invalidateBody);
  const invalidate = instantiate(invalidateBody);
  listeners.set('cp:session-invalidated', invalidate);
  return {
    api, state, mutations, verification, callback, verificationSequence,
    fail(index) { requests[index].reject(new Error('synthetic transport failure')); },
    resolve(index, payload, status = 200) {
      requests[index].resolve({ ok: status >= 200 && status < 300, status,
        json: async () => payload });
    },
    requestCount: () => requests.length,
  };
}

test('old verification cannot end loading while a replacement-session verification is pending', async t => {
  const f = await fixture(t);
  const old = f.verification();
  f.api.setSession('session-b', user(2), EXPIRY);
  const current = f.verification();
  f.resolve(0, {}, 503);
  await old;
  assert.equal(f.state.isLoading, true);
  f.resolve(1, { user: user(2), session: { expires_at: EXPIRY } });
  await current;
  assert.equal(f.state.isLoading, false);
  assert.equal(f.state.user.id, 2);
});

for (const oldStatus of [200, 503]) {
  test(`older same-session HTTP${oldStatus} cannot replace the latest successful verification`, async t => {
    const f = await fixture(t);
    const old = f.verification();
    const current = f.verification();
    f.resolve(1, { user: user(2), session: { expires_at: EXPIRY } });
    await current;
    f.resolve(0, { user: user(1), session: { expires_at: EXPIRY } }, oldStatus);
    await old;
    assert.equal(f.state.isAuthenticated, true);
    assert.equal(f.state.sessionVerificationError, false);
    assert.equal(f.state.user.id, 2);
    assert.equal(f.api.getUserData().id, 2);
  });
}

test('older success cannot convert a newer unavailable verification into authenticated state', async t => {
  const f = await fixture(t);
  const old = f.verification();
  const current = f.verification();
  f.resolve(1, {}, 503);
  await current;
  f.resolve(0, { user: user(1), session: { expires_at: EXPIRY } });
  await old;
  assert.equal(f.state.isAuthenticated, false);
  assert.equal(f.state.sessionVerificationError, true);
  assert.equal(f.api.getUserData(), null);
});

for (const method of ['login', 'register']) {
  test(`accepted ${method} completes loading and invalidates a pending verification`, async t => {
    const f = await fixture(t);
    const old = f.verification();
    const pending = f.callback(method, method === 'login' ? 'credentials' : 'userData')({});
    f.resolve(1, { user: user(2), session_token: 'session-b', expires_at: EXPIRY });
    await pending;
    assert.equal(f.state.isLoading, false);
    const before = f.mutations.length;
    f.resolve(0, {}, 503);
    await old;
    assert.equal(f.mutations.length, before);
    assert.equal(f.state.user.id, 2);
  });
}

test('completed logout finishes loading without waiting for the old verification', async t => {
  const f = await fixture(t);
  const old = f.verification();
  const pending = f.callback('logout')();
  f.resolve(1, {});
  await pending;
  assert.equal(f.state.isLoading, false);
  const before = f.mutations.length;
  f.resolve(0, { user: user(1) });
  await old;
  assert.equal(f.mutations.length, before);
  assert.equal(f.state.isAuthenticated, false);
});

test('session invalidation supersedes a pending verification without a late UI write', async t => {
  const f = await fixture(t);
  const old = f.verification();
  f.api.invalidateSession('synthetic invalidation');
  const before = f.mutations.length;
  f.resolve(0, {}, 503);
  await old;
  assert.equal(f.state.isLoading, false);
  assert.equal(f.mutations.length, before);
});

test('current successful verification still completes normally', async t => {
  const f = await fixture(t);
  const pending = f.verification();
  f.resolve(0, { user: user(1), session: { expires_at: EXPIRY } });
  await pending;
  assert.equal(f.state.isAuthenticated, true);
  assert.equal(f.state.isLoading, false);
  assert.equal(f.state.sessionVerificationError, false);
  assert.equal(f.api.getUserData().id, 1);
});

test('current unavailable verification still denies authentication and offers recovery', async t => {
  const f = await fixture(t);
  const pending = f.verification();
  f.resolve(0, {}, 503);
  await pending;
  assert.equal(f.state.isAuthenticated, false);
  assert.equal(f.state.isLoading, false);
  assert.equal(f.state.sessionVerificationError, true);
});

test('missing token finishes loading without a network request', async t => {
  const f = await fixture(t);
  f.api.clearSession();
  await f.verification();
  assert.equal(f.state.isLoading, false);
  assert.equal(f.state.isAuthenticated, false);
  assert.equal(f.requestCount(), 0);
});

test('a late same-token 401 still invalidates the session after a newer success', async t => {
  const f = await fixture(t);
  const old = f.verification();
  const current = f.verification();
  f.resolve(1, { user: user(2), session: { expires_at: EXPIRY } });
  await current;
  f.resolve(0, { error: 'synthetic unauthorized' }, 401);
  await old;
  assert.equal(f.api.getSessionToken(), null);
  assert.equal(f.state.user, null);
  assert.equal(f.state.isAuthenticated, false);
  assert.equal(f.state.isLoading, false);
});

test('current unauthorized verification still clears the session and UI', async t => {
  const f = await fixture(t);
  const pending = f.verification();
  f.resolve(0, { error: 'synthetic unauthorized' }, 401);
  await pending;
  assert.equal(f.api.getSessionToken(), null);
  assert.equal(f.state.isAuthenticated, false);
  assert.equal(f.state.isLoading, false);
  assert.equal(f.state.sessionVerificationError, false);
});

test('older transport failure cannot change a newer verification result', async t => {
  const f = await fixture(t);
  const old = f.verification();
  const current = f.verification();
  f.resolve(1, { user: user(2) });
  await current;
  const before = f.mutations.length;
  f.fail(0);
  await old;
  assert.equal(f.mutations.length, before);
  assert.equal(f.state.user.id, 2);
  assert.equal(f.state.sessionVerificationError, false);
});

test('stale logout cannot end loading for a replacement verification', async t => {
  const f = await fixture(t);
  const logout = f.callback('logout')();
  f.api.setSession('session-b', user(2), EXPIRY);
  const verification = f.verification();
  f.resolve(0, {});
  assert.deepEqual(await logout, { stale: true });
  assert.equal(f.state.isLoading, true);
  f.resolve(1, { user: user(2) });
  await verification;
  assert.equal(f.state.isLoading, false);
  assert.equal(f.state.user.id, 2);
});

function initializeEffect(f) {
  const body = source.match(/\/\/ Initialize authentication state\.\n {2}useEffect\(\(\) => \{([\s\S]*?)\n {2}\}, \[verifyStoredSession\]\);/)?.[1];
  assert.ok(body, 'execute the actual initialization effect, including cleanup');
  let pending;
  const cleanup = new Function('verifyStoredSession', 'verificationSequence', body)(
    () => { pending = f.verification(); }, f.verificationSequence,
  );
  assert.equal(typeof cleanup, 'function');
  return { pending, cleanup };
}

test('initialization cleanup prevents a late verification from writing UI state', async t => {
  const f = await fixture(t);
  const effect = initializeEffect(f);
  effect.cleanup();
  const before = f.mutations.length;
  f.resolve(0, { user: user(1) });
  await effect.pending;
  assert.equal(f.mutations.length, before);
});

test('setup-cleanup-setup replay leaves loading owned by the latest effect', async t => {
  const f = await fixture(t);
  const old = initializeEffect(f);
  old.cleanup();
  const current = initializeEffect(f);
  f.resolve(0, {}, 503);
  await old.pending;
  assert.equal(f.state.isLoading, true);
  f.resolve(1, { user: user(2) });
  await current.pending;
  assert.equal(f.state.isLoading, false);
  assert.equal(f.state.user.id, 2);
  current.cleanup();
});

test('verification sequence storage is instance-local stable React ref state', () => {
  assert.match(source, /import React, \{[^}]*\buseRef\b[^}]*\} from "react"/);
  assert.match(source, /const verificationSequence = useRef\(0\)/);
  assert.ok(source.indexOf('const verificationSequence = useRef(0)') > source.indexOf('export const AuthProvider'));
});
