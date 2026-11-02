import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const authSource = readFileSync(new URL('../../contexts/AuthContext.jsx', import.meta.url), 'utf8');
const apiCallBody = authSource.match(/const apiCall = async \(endpoint, options = \{\}\) => \{([\s\S]*?)\n {2}\};/)?.[1];
assert.ok(apiCallBody);
const actionSource = readFileSync(new URL('../../pages/ActionCenterPage.jsx', import.meta.url), 'utf8');
const rejectionBody = actionSource.match(/function RejectModal[\s\S]*?async function submit\(\) \{([\s\S]*?)\n {2}\}/)?.[1];
assert.ok(rejectionBody);

async function fixture(t) {
  const originalWindow = globalThis.window;
  const originalFetch = globalThis.fetch;
  const values = new Map([['changepreneurship_session_token', 'session-a']]);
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
  t.after(() => {
    globalThis.window = originalWindow;
    globalThis.fetch = originalFetch;
  });
  const { default: api } = await import(`../api.js?confirmation=${crypto.randomUUID()}`);
  return { api, events };
}

for (const [name, body, status] of [
  ['HTML fallback', '<html>not an API receipt</html>', 200],
  ['truncated JSON', '{"saved":', 201],
  ['empty JSON response', '', 200],
  ['empty accepted response', '', 202],
]) {
  test(`${name} cannot acknowledge a JSON mutation`, async t => {
    const { api, events } = await fixture(t);
    let calls = 0;
    globalThis.fetch = async () => { calls += 1; return new Response(body, { status }); };
    const result = await api.post('/controlled-mutation', { value: 'synthetic' });
    assert.equal(result.success, false);
    assert.equal(result.code, 'INVALID_RESPONSE');
    assert.equal(result.outcomeUnconfirmed, true);
    assert.equal(result.status, status);
    assert.equal(calls, 1, 'do not automatically retry an uncertain mutation');
    assert.equal(api.getSessionToken(), 'session-a');
    assert.deepEqual(events, []);
  });
}

for (const name of ['SyntaxError', 'AbortError', 'TypeError']) {
  test(`body ${name} cannot become success or expose parser diagnostics`, async t => {
    const { api } = await fixture(t);
    globalThis.fetch = async () => ({
      ok: true, status: 200,
      json: async () => {
        const detail = 'synthetic-private-body-fragment';
        throw name === 'AbortError' ? new DOMException(detail, name)
          : name === 'TypeError' ? new TypeError(detail) : new SyntaxError(detail);
      },
    });
    const result = await api.get('/controlled-read');
    assert.equal(result.success, false);
    assert.equal(result.code, 'INVALID_RESPONSE');
    assert.equal(result.outcomeUnconfirmed, true);
    assert.doesNotMatch(JSON.stringify(result), /synthetic-private-body-fragment/);
  });
}

for (const status of [204, 205]) {
  test(`HTTP${status} remains successful without attempting JSON parsing`, async t => {
    const { api } = await fixture(t);
    let reads = 0;
    globalThis.fetch = async () => ({ ok: true, status, json: async () => {
      reads += 1;
      throw new SyntaxError('no body by HTTP semantics');
    } });
    assert.deepEqual(await api.delete('/controlled-resource'), { success: true, data: null });
    assert.equal(reads, 0);
  });
}

test('HEAD method is forwarded to response handling and never parses an absent body', async t => {
  const { api } = await fixture(t);
  let reads = 0;
  globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => {
    reads += 1;
    throw new SyntaxError('HEAD has no body');
  } });
  assert.deepEqual(await api.request('/controlled-resource', { method: 'head' }), { success: true, data: null });
  assert.equal(reads, 0);
});

for (const status of [200, 401]) {
  test(`AuthProvider apiCall forwards HEAD semantics for HTTP${status}`, async t => {
    const { api, events } = await fixture(t);
    let reads = 0;
    globalThis.fetch = async () => ({
      ok: status === 200, status, statusText: 'Controlled',
      json: async () => { reads += 1; throw new SyntaxError('HEAD has no body'); },
    });
    // Execute the actual callback body, not React/JSX rendering.
    const apiCall = new Function('apiService', `return async (endpoint, options = {}) => {${apiCallBody}};`)(api);
    if (status === 401) await assert.rejects(apiCall('/controlled-head', { method: 'HEAD' }), /Session expired/);
    else assert.deepEqual(await apiCall('/controlled-head', { method: 'HEAD' }), { success: true, data: null });
    assert.equal(reads, 0);
    assert.equal(events.length, status === 401 ? 1 : 0);
  });
}

test('AuthProvider apiCall preserves default JSON handling without a method override', async t => {
  const { api } = await fixture(t);
  globalThis.fetch = async () => Response.json({ value: 1 });
  const apiCall = new Function('apiService', `return async (endpoint, options = {}) => {${apiCallBody}};`)(api);
  assert.deepEqual(await apiCall('/controlled-get'), { success: true, data: { value: 1 } });
});

test('bodyless HTTP304 stays a non-success without attempting JSON parsing', async t => {
  const { api } = await fixture(t);
  let reads = 0;
  globalThis.fetch = async () => ({ ok: false, status: 304, statusText: 'Not Modified', json: async () => {
    reads += 1; throw new SyntaxError('no content');
  } });
  const result = await api.get('/controlled-resource');
  assert.equal(result.success, false);
  assert.equal(result.status, 304);
  assert.equal(reads, 0);
});

test('bodyless success cannot bypass session ownership', async t => {
  const { api } = await fixture(t);
  const old = api.captureSession();
  api.setSession('session-b', { id: 2 }, '2030-01-01T00:00:00Z');
  assert.deepEqual(await api.handleResponse({ ok: true, status: 204 }, old), {
    success: false, stale: true, status: 204,
  });
});

for (const data of [{ data: { saved: true } }, [], 'text', null]) {
  test(`valid JSON shape ${JSON.stringify(data)} keeps its existing transport contract`, async t => {
    const { api } = await fixture(t);
    globalThis.fetch = async () => Response.json(data);
    const result = await api.get('/controlled-json');
    assert.deepEqual(result, {
      success: true, data: data && typeof data === 'object' && 'data' in data ? data.data : data,
    });
  });
}

for (const status of [401, 402, 403, 429, 503]) {
  test(`unreadable HTTP${status} keeps status-specific failure behavior`, async t => {
    const { api, events } = await fixture(t);
    globalThis.fetch = async () => new Response('<html>no JSON</html>', {
      status, headers: { 'Retry-After': '13' },
    });
    const result = await api.get('/controlled-error');
    assert.equal(result.success, false);
    assert.equal(result.status, status);
    assert.notEqual(result.code, 'INVALID_RESPONSE');
    assert.equal(events.length, status === 401 ? 1 : 0);
    if (status === 402) assert.equal(result.requiresCredits, true);
    if (status === 429) assert.equal(result.retryAfterSeconds, 13);
  });
}

test('a delayed malformed body from an old session is inert', async t => {
  const { api, events } = await fixture(t);
  let rejectBody;
  globalThis.fetch = async () => ({
    ok: true, status: 200, json: () => new Promise((_resolve, reject) => { rejectBody = reject; }),
  });
  const pending = api.post('/controlled-mutation', {});
  await new Promise(resolve => setImmediate(resolve));
  api.setSession('session-b', { id: 2 }, '2030-01-01T00:00:00Z');
  rejectBody(new SyntaxError('old private fragment'));
  assert.deepEqual(await pending, { success: false, stale: true, status: 200 });
  assert.equal(api.getSessionToken(), 'session-b');
  assert.deepEqual(events, []);
});

for (const valid of [false, true]) {
  test(`actual action-rejection callback acknowledges only readable JSON: valid=${valid}`, async t => {
    const { api } = await fixture(t);
    let completed = 0;
    let requests = 0;
    const errors = [];
    const loading = [];
    globalThis.fetch = async () => {
      requests += 1;
      return valid ? Response.json({ action: { status: 'REJECTED' } })
        : new Response('<html>not an action receipt</html>', { status: 200 });
    };
    // Actual application callback + real API service + native Response parsing;
    // no JSX render, backend execution or fake rejection implementation.
    const submit = new Function('apiService', 'reason', 'actionId', 'setErr', 'setLoading', 't', 'onDone',
      `return async () => {${rejectionBody}};`)(
      api, 'Synthetic reason', 42, value => errors.push(value), value => loading.push(value),
      key => key, () => { completed += 1; },
    );
    await submit();
    assert.equal(requests, 1);
    assert.equal(completed, valid ? 1 : 0);
    assert.deepEqual(loading, [true, false]);
    if (valid) assert.deepEqual(errors, []);
    else assert.match(errors[0], /could not be confirmed.*before retrying/);
  });
}
