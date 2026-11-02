import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const authSource = readFileSync(new URL('../../contexts/AuthContext.jsx', import.meta.url), 'utf8');
const profileSource = readFileSync(new URL('../../components/ProfileSettings.jsx', import.meta.url), 'utf8');

function authCallback(name, parameter, api, mutations) {
  const body = authSource.match(new RegExp(`const ${name} = async \\(${parameter}\\) => \\{([\\s\\S]*?)\\n  \\};`))?.[1];
  assert.ok(body);
  return new Function('apiService', 'rotateDeletionSessionGeneration', 'setSessionVerificationError',
    'setUser', 'setIsAuthenticated', 'verificationSequence', 'setIsLoading', `return async (${parameter}) => {${body}};`)(
    api, () => mutations.push(['rotate']), value => mutations.push(['verification', value]),
    value => mutations.push(['user', value]), value => mutations.push(['authenticated', value]),
    { current: 0 }, value => mutations.push(['loading', value]),
  );
}

function rotateBeforeConsumer(api, method, rotate) {
  const actual = api[method].bind(api);
  api[method] = (...args) => {
    const pending = actual(...args);
    // Keep the actual request/service algorithm. Rotate only at the consumer's
    // await boundary to model another completed authentication in that gap.
    pending.then(rotate);
    return pending;
  };
}

const EXPIRY = '2030-01-01T00:00:00Z';
const user = id => ({ id, username: `synthetic-${id}` });
const authentication = (id, token) => ({ user: user(id), session_token: token, expires_at: EXPIRY });

async function fixture(t) {
  const originalWindow = globalThis.window;
  const originalFetch = globalThis.fetch;
  const values = new Map([['changepreneurship_session_token', 'session-a']]);
  const requests = [];
  const events = [];
  globalThis.window = {
    sessionStorage: {
      getItem: key => values.get(key) ?? null,
      setItem: (key, value) => values.set(key, String(value)),
      removeItem: key => values.delete(key),
    },
    localStorage: { removeItem() {} },
    dispatchEvent: event => { events.push(event); return true; },
  };
  globalThis.fetch = (url, options) => new Promise(resolve => {
    requests.push({ url, options, resolve });
  });
  t.after(() => {
    globalThis.window = originalWindow;
    globalThis.fetch = originalFetch;
  });
  const { default: api } = await import(`../api.js?auth-mutation=${crypto.randomUUID()}`);
  return {
    api, requests, events, storage: globalThis.window.sessionStorage, values,
    resolve(index, payload, status = 200) {
      requests[index].resolve({ ok: status >= 200 && status < 300, status, json: async () => payload });
    },
  };
}

test('old verification cannot apply its user to a concurrently accepted login token', async t => {
  const state = await fixture(t);
  const verification = state.api.verifySession();
  const login = state.api.login({ username: 'synthetic-2', password: 'synthetic' });
  state.resolve(1, authentication(2, 'session-b'));
  state.resolve(0, { user: user(1), session: { expires_at: EXPIRY } });
  const [oldResult, loginResult] = await Promise.all([verification, login]);
  assert.equal(loginResult.success, true);
  assert.equal(state.api.getSessionToken(), 'session-b');
  assert.equal(state.api.getUserData().id, 2);
  assert.equal(oldResult.stale, true);
});

for (const method of ['login', 'register']) {
  test(`older ${method} cannot overwrite a concurrently accepted replacement session`, async t => {
    const state = await fixture(t);
    const old = state.api[method]({ username: 'synthetic-3', password: 'synthetic' });
    const replacement = state.api.login({ username: 'synthetic-2', password: 'synthetic' });
    state.resolve(1, authentication(2, 'session-b'));
    state.resolve(0, authentication(3, 'session-c'));
    const [oldResult, current] = await Promise.all([old, replacement]);
    assert.equal(current.success, true);
    assert.equal(state.api.getSessionToken(), 'session-b');
    assert.equal(state.api.getUserData().id, 2);
    assert.equal(oldResult.stale, true);
  });
}

test('login accepted before its continuation cannot resurrect a completed logout', async t => {
  const state = await fixture(t);
  const login = state.api.login({ username: 'synthetic-2', password: 'synthetic' });
  const logout = state.api.logout();
  state.resolve(1, {});
  state.resolve(0, authentication(2, 'session-b'));
  const [loginResult] = await Promise.all([login, logout]);
  assert.equal(state.api.getSessionToken(), null);
  assert.equal(state.api.getUserData(), null);
  assert.equal(loginResult.stale, true);
});

test('a stale legacy-profile 404 cannot become a successful empty current profile', async t => {
  const state = await fixture(t);
  const profile = state.api.getProfile();
  state.api.setSession('session-b', user(2), EXPIRY);
  state.resolve(0, {}, 404);
  assert.deepEqual(await profile, { success: false, stale: true, status: 404 });
  assert.equal(state.api.getUserData().id, 2);
});

test('current verification still applies authoritative user and expiry data', async t => {
  const state = await fixture(t);
  const verification = state.api.verifySession();
  state.resolve(0, { user: user(1), session: { expires_at: EXPIRY } });
  assert.equal((await verification).success, true);
  assert.equal(state.api.getSessionToken(), 'session-a');
  assert.deepEqual(state.api.getUserData(), { ...user(1), expiresAt: EXPIRY });
});

test('a current legacy-profile 404 retains its existing empty-profile compatibility', async t => {
  const state = await fixture(t);
  const profile = state.api.getProfile();
  state.resolve(0, {}, 404);
  assert.deepEqual(await profile, { success: true, data: { user: null, profile: null } });
});

test('accepted authentication carries immutable local provenance without changing its server data', async t => {
  const state = await fixture(t);
  const payload = authentication(2, 'session-b');
  const pending = state.api.login({ username: 'synthetic-2', password: 'synthetic' });
  state.resolve(0, payload);
  const result = await pending;
  assert.deepEqual(result.data, payload);
  assert.equal(Object.isFrozen(result.authSession), true);
  assert.equal(state.api.isSessionCurrent(result.authSession), true);
});

test('expiry cleanup cannot clear a token changed by another storage consumer', async t => {
  const state = await fixture(t);
  state.api.setSession('session-a', user(1), '2000-01-01T00:00:00Z');
  const originalRead = state.storage.getItem;
  let reads = 0;
  state.storage.getItem = key => {
    if (++reads === 2) state.values.set('changepreneurship_session_token', 'session-b');
    return originalRead(key);
  };
  const result = await state.api.verifySession();
  assert.equal(state.api.getSessionToken(), 'session-b');
  assert.equal(result.stale, true);
  assert.deepEqual(state.events, []);
  assert.equal(state.requests.length, 0);
});

test('current expired session still clears and emits its ordinary invalidation', async t => {
  const state = await fixture(t);
  state.api.setSession('session-a', user(1), '2000-01-01T00:00:00Z');
  const result = await state.api.verifySession();
  assert.equal(result.status, 401);
  assert.equal(state.api.getSessionToken(), null);
  assert.equal(state.events.length, 1);
  assert.equal(state.requests.length, 0);
});

for (const method of ['login', 'register']) {
  for (const reused of [false, true]) {
    test(`AuthProvider ${method} cannot apply a stale accepted result with reused token=${reused}`, async t => {
      const state = await fixture(t);
      const mutations = [];
      const callback = authCallback(method, method === 'login' ? 'credentials' : 'userData', state.api, mutations);
      rotateBeforeConsumer(state.api, method, () => {
        if (reused) state.api.clearSession();
        state.api.setSession(reused ? 'session-b' : 'session-c', user(reused ? 2 : 3), EXPIRY);
      });
      const pending = callback({ username: 'synthetic-2', password: 'synthetic' });
      state.resolve(0, authentication(2, 'session-b'));
      assert.deepEqual(await pending, { success: false, stale: true });
      assert.deepEqual(mutations, []);
      assert.equal(state.api.getUserData().id, reused ? 2 : 3);
    });
  }

  test(`current AuthProvider ${method} still authenticates and rotates deletion generation`, async t => {
    const state = await fixture(t);
    const mutations = [];
    const callback = authCallback(method, method === 'login' ? 'credentials' : 'userData', state.api, mutations);
    const pending = callback({ username: 'synthetic-2', password: 'synthetic' });
    state.resolve(0, authentication(2, 'session-b'));
    const result = await pending;
    assert.equal(result.success, true);
    assert.deepEqual(mutations, [['rotate'], ['verification', false], ['user', user(2)], ['authenticated', true], ['loading', false]]);
  });
}

test('AuthProvider profile callback checks its owner again after the service await', async t => {
  const state = await fixture(t);
  const mutations = [];
  const callback = authCallback('getProfile', '', state.api, mutations);
  rotateBeforeConsumer(state.api, 'getProfile', () => state.api.setSession('session-b', user(2), EXPIRY));
  const pending = callback();
  state.resolve(0, { user: user(1), profile: {} });
  assert.deepEqual(await pending, { success: false, stale: true });
  assert.deepEqual(mutations, []);
});

test('private profile-load callback cannot apply payload after its session changes', async t => {
  const state = await fixture(t);
  const mutations = [];
  const body = profileSource.match(/const loadProfile = async \(\) => \{([\s\S]*?)\n {4}\};/)?.[1];
  assert.ok(body);
  const callback = new Function('apiService', 'cancelled', 'setProfileLoadError', 'setResumeAnalysis', 'setResumeData',
    `return async () => {${body}};`)(state.api, false, () => {},
    value => mutations.push(['analysis', value]), value => mutations.push(['resume', value]));
  rotateBeforeConsumer(state.api, 'getProfile', () => state.api.setSession('session-b', user(2), EXPIRY));
  const pending = callback();
  state.resolve(0, { user: user(1), profile: { resume_data: { synthetic: 'old-owner' } } });
  await pending;
  assert.deepEqual(mutations, []);
});

test('current private profile-load callback still applies current resume content', async t => {
  const state = await fixture(t);
  const mutations = [];
  const body = profileSource.match(/const loadProfile = async \(\) => \{([\s\S]*?)\n {4}\};/)?.[1];
  const callback = new Function('apiService', 'cancelled', 'setProfileLoadError', 'setResumeAnalysis', 'setResumeData',
    `return async () => {${body}};`)(state.api, false, () => {},
    value => mutations.push(['analysis', value]), value => mutations.push(['resume', value]));
  const pending = callback();
  state.resolve(0, { user: user(1), profile: { resume_data: { synthetic: 'current' } } });
  await pending;
  assert.deepEqual(mutations, [['analysis', null], ['resume', { synthetic: 'current' }]]);
});

test('profile view isolates retained private state by owner and session generation, not token', () => {
  assert.match(profileSource, /const ProfileSettingsContent = \(\) =>/);
  const wrapper = profileSource.match(/const ProfileSettings = \(\) => \{([\s\S]*?)\n\};/)?.[1];
  assert.ok(wrapper);
  assert.match(wrapper, /const generation = apiService\.captureSession\(\)\.generation/);
  assert.ok(wrapper.includes('key={`${user?.id ?? "anonymous"}:${generation}`}'));
  assert.doesNotMatch(wrapper, /sessionToken|\.token/);
});
