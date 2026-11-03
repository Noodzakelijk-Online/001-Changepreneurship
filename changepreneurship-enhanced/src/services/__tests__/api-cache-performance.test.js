import assert from 'node:assert/strict';
import test from 'node:test';

class MemoryStorage {
  constructor(entries = []) {
    this.values = new Map(entries);
  }
  getItem(key) { return this.values.get(key) ?? null; }
  setItem(key, value) { this.values.set(key, String(value)); }
  removeItem(key) { this.values.delete(key); }
}

test('in-flight GET requests are deduplicated into a single network call', async (t) => {
  const originalWindow = globalThis.window;
  const originalFetch = globalThis.fetch;
  const tokenKey = 'changepreneurship_session_token';
  const sessionStorage = new MemoryStorage([[tokenKey, 'cache-test-token']]);
  const requests = [];

  globalThis.window = {
    localStorage: new MemoryStorage(),
    sessionStorage,
    dispatchEvent: () => true,
  };
  globalThis.fetch = async (url, options) => {
    requests.push({ url, options });
    // Simulate realistic 20ms network latency
    await new Promise(resolve => setTimeout(resolve, 20));
    return {
      ok: true,
      status: 200,
      statusText: 'OK',
      json: async () => ({ success: true, data: { value: 42 } }),
    };
  };
  t.after(() => {
    globalThis.window = originalWindow;
    globalThis.fetch = originalFetch;
  });

  const { default: apiService } = await import(`../api.js?dedupe-test=${Date.now()}`);

  // Dispatch 3 concurrent requests to the exact same endpoint
  const [res1, res2, res3] = await Promise.all([
    apiService.get('/v1/venture-builder/components'),
    apiService.get('/v1/venture-builder/components'),
    apiService.get('/v1/venture-builder/components'),
  ]);

  // Only ONE network request should have been made
  assert.equal(requests.length, 1);
  assert.equal(res1.data.value, 42);
  assert.equal(res2.data.value, 42);
  assert.equal(res3.data.value, 42);

  // Subsequent request within TTL hits cache (0 additional network calls)
  const res4 = await apiService.get('/v1/venture-builder/components');
  assert.equal(requests.length, 1);
  assert.equal(res4.data.value, 42);

  // Mutation clears the cache
  await apiService.post('/v1/venture-builder/components', { updated: true });
  assert.equal(requests.length, 2);

  // After mutation, next GET triggers fresh network request
  await apiService.get('/v1/venture-builder/components');
  assert.equal(requests.length, 3);
});

test('apiService.peekCache and apiService.preload allow instant synchronous cache access and preloading', async (t) => {
  const originalWindow = globalThis.window;
  const originalFetch = globalThis.fetch;
  const tokenKey = 'changepreneurship_session_token';
  const sessionStorage = new MemoryStorage([[tokenKey, 'peek-test-token']]);
  const requests = [];

  globalThis.window = {
    localStorage: new MemoryStorage(),
    sessionStorage,
    dispatchEvent: () => true,
  };
  globalThis.fetch = async (url, options) => {
    requests.push({ url, options });
    return {
      ok: true,
      status: 200,
      statusText: 'OK',
      json: async () => ({ success: true, data: { items: [1, 2, 3] } }),
    };
  };
  t.after(() => {
    globalThis.window = originalWindow;
    globalThis.fetch = originalFetch;
  });

  const { default: apiService } = await import(`../api.js?peek-test=${Date.now()}`);

  // Before fetch, peekCache returns null
  assert.equal(apiService.peekCache('/v1/actions/pending'), null);

  // Preload warms the cache in background
  await apiService.preload('/v1/actions/pending');
  assert.equal(requests.length, 1);

  // Now peekCache synchronously returns the preloaded payload in 0ms!
  const cached = apiService.peekCache('/v1/actions/pending');
  assert.ok(cached);
  assert.deepEqual(cached.data.items, [1, 2, 3]);

  // Auth endpoints are never cached or peeked
  assert.equal(apiService.peekCache('/auth/verify'), null);
});

