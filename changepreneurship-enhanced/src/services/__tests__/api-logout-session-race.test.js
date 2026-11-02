import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const TOKEN_KEY = 'changepreneurship_session_token';
const authSource = readFileSync(new URL('../../contexts/AuthContext.jsx', import.meta.url), 'utf8');
const logoutBody = authSource.match(/ {2}const logout = async \(\) => \{([\s\S]*?)\n {2}\};/)?.[1];
assert.ok(logoutBody, 'exercise the actual AuthProvider logout callback');
const navigationSource = readFileSync(new URL('../../components/layout/SideNav.jsx', import.meta.url), 'utf8');
const navigationBody = navigationSource.match(/ {2}const handleLogout = async \(\) => \{([\s\S]*?)\n {2}\}\n {2}const navProps/)?.[1];
assert.ok(navigationBody, 'exercise the actual navigation logout callback');

class MemoryStorage {
  constructor() { this.values = new Map([[TOKEN_KEY, 'session-a']]); }
  getItem(key) { return this.values.get(key) ?? null; }
  setItem(key, value) { this.values.set(key, String(value)); }
  removeItem(key) { this.values.delete(key); }
}

async function fixture(t) {
  const originalWindow = globalThis.window;
  const originalFetch = globalThis.fetch;
  const storage = new MemoryStorage();
  const events = [];
  let finish;
  let fail;
  let sent;
  globalThis.window = {
    sessionStorage: storage,
    localStorage: new MemoryStorage(),
    dispatchEvent: event => { events.push(event); return true; },
  };
  globalThis.fetch = (url, options) => new Promise((resolve, reject) => {
    sent = { url, options };
    finish = resolve;
    fail = reject;
  });
  t.after(() => {
    globalThis.window = originalWindow;
    globalThis.fetch = originalFetch;
  });
  const { default: api } = await import(`../api.js?logout-race=${crypto.randomUUID()}`);
  const mutations = [];
  // Execute the production callback body with controlled state setters. This
  // is callback-level proof, not a React render or browser interaction test.
  const providerLogout = new Function(
    'apiService', 'setSessionVerificationError', 'setUser', 'setIsAuthenticated', 'verificationSequence', 'setIsLoading',
    `return async () => {${logoutBody}};`,
  )(api, value => mutations.push(['verification', value]),
    value => mutations.push(['user', value]), value => mutations.push(['authenticated', value]),
    { current: 0 }, value => mutations.push(['loading', value]));
  return {
    api, storage, events, mutations, providerLogout,
    sent: () => sent,
    settle(kind) {
      if (kind === 'network') { fail(new Error('Synthetic connection failure')); return; }
      finish({
        ok: kind === 'success', status: kind === 'success' ? 200 : 401,
        statusText: kind === 'success' ? 'OK' : 'Unauthorized',
        json: async () => kind === 'success' ? {} : { error: 'Old session expired' },
      });
    },
  };
}

function navigation(state, routes) {
  return new Function('apiService', 'logout', 'closeMobile', 'navigate',
    `return async () => {${navigationBody}};`)(
    state.api, state.providerLogout, () => {}, path => routes.push(path),
  );
}

for (const layer of ['api', 'provider']) {
  for (const replacement of ['different-token', 'reused-token']) {
    for (const outcome of ['success', 'unauthorized', 'network']) {
      test(`${layer} late logout (${outcome}) preserves ${replacement} replacement session`, async t => {
        const state = await fixture(t);
        const pending = layer === 'api' ? state.api.logout() : state.providerLogout();
        assert.equal(state.sent().options.headers.Authorization, 'Bearer session-a');
        assert.equal(state.sent().options.method, 'POST');
        assert.match(state.sent().url, /\/auth\/logout$/);
        const oldSession = state.api.captureSession();
        const token = replacement === 'reused-token' ? 'session-a' : 'session-b';
        if (replacement === 'reused-token') state.api.clearSession();
        state.api.setSession(token, { id: 2, username: 'replacement-owner' }, '2030-01-01T00:00:00Z');
        assert.equal(state.api.isSessionCurrent(oldSession), false);
        state.settle(outcome);
        const result = await pending;
        if (layer === 'provider') assert.deepEqual(result, { stale: true });
        assert.equal(state.api.getSessionToken(), token);
        assert.equal(state.storage.getItem(TOKEN_KEY), token);
        assert.equal(state.api.getUserData().id, 2);
        assert.deepEqual(state.events, []);
        assert.deepEqual(state.mutations, []);
      });
    }
  }
}

for (const outcome of ['success', 'unauthorized', 'network']) {
  test(`current-session logout still clears local auth state after ${outcome}`, async t => {
    const state = await fixture(t);
    const pending = state.providerLogout();
    state.settle(outcome);
    assert.deepEqual(await pending, { stale: false });
    assert.equal(state.api.getSessionToken(), null);
    assert.equal(state.storage.getItem(TOKEN_KEY), null);
    assert.equal(state.api.getUserData(), null);
    assert.deepEqual(state.mutations, [
      ['verification', false], ['user', null], ['authenticated', false], ['loading', false],
    ]);
    assert.equal(state.events.length, outcome === 'unauthorized' ? 1 : 0);
  });
}

for (const replacement of ['different-token', 'reused-token']) {
  test(`deferred draft sign-out does not start logout for a ${replacement} session`, async t => {
    const state = await fixture(t);
    const routes = [];
    let proceed;
    globalThis.window.dispatchEvent = event => { proceed = event.detail.proceed; return false; };
    await navigation(state, routes)();
    assert.equal(typeof proceed, 'function');
    assert.equal(state.sent(), undefined);
    const token = replacement === 'reused-token' ? 'session-a' : 'session-b';
    if (replacement === 'reused-token') state.api.clearSession();
    state.api.setSession(token, { id: 2 }, '2030-01-01T00:00:00Z');
    await proceed();
    assert.equal(state.sent(), undefined);
    assert.equal(state.api.getSessionToken(), token);
    assert.deepEqual(routes, []);
    assert.deepEqual(state.mutations, []);
  });
}

test('late completed sign-out cannot navigate a replacement session to login', async t => {
  const state = await fixture(t);
  const routes = [];
  const pending = navigation(state, routes)();
  state.api.setSession('session-b', { id: 2 }, '2030-01-01T00:00:00Z');
  state.settle('success');
  await pending;
  assert.equal(state.api.getSessionToken(), 'session-b');
  assert.deepEqual(routes, []);
  assert.deepEqual(state.mutations, []);
});

test('current-session sign-out still navigates to login after local cleanup', async t => {
  const state = await fixture(t);
  const routes = [];
  const pending = navigation(state, routes)();
  state.settle('success');
  await pending;
  assert.equal(state.api.getSessionToken(), null);
  assert.deepEqual(routes, ['/login']);
});

test('remaining logout consumers check stale completion before their follow-up effect', () => {
  for (const [file, effect] of [
    ['components/UserProfile.jsx', 'setIsDropdownOpen(false)'],
    ['components/layout/AppSidebar.jsx', "navigate('/')"],
    ['pages/AccountSettingsPage.jsx', "navigate('/login'"],
    ['pages/WorkspaceInvitationPage.jsx', "navigate('/login'"],
    ['pages/OnboardingPage.jsx', "navigate('/login'"],
  ]) {
    const source = readFileSync(new URL(`../../${file}`, import.meta.url), 'utf8');
    const afterLogout = source.slice(source.indexOf('const result = await logout()'));
    assert.ok(afterLogout.startsWith('const result = await logout()'), file);
    const staleReturn = afterLogout.indexOf('if (result?.stale)');
    assert.ok(staleReturn >= 0 && staleReturn < afterLogout.indexOf(effect), file);
    assert.match(afterLogout.slice(staleReturn, afterLogout.indexOf(effect)), /return/);
  }
});
