const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const zlib = require('node:zlib');
const {
  IMMUTABLE_CACHE_CONTROL,
  acceptsEncoding,
  createStaticAssetMiddleware,
} = require('./staticAssetPolicy.cjs');

test('acceptsEncoding respects q=0 exclusions', () => {
  assert.equal(acceptsEncoding('gzip, deflate, br', 'br'), true);
  assert.equal(acceptsEncoding('br;q=0, gzip;q=1', 'br'), false);
  assert.equal(acceptsEncoding('gzip;q=0.0', 'gzip'), false);
});

test('createStaticAssetMiddleware precompresses, caches, and serves immutable /assets/*', t => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'cp-static-test-'));
  t.after(() => fs.rmSync(tmp, { recursive: true, force: true }));
  const distDir = path.join(tmp, 'dist');
  const assetsDir = path.join(distDir, 'assets');
  fs.mkdirSync(assetsDir, { recursive: true });
  const rawJs = 'export const items = ' + JSON.stringify(Array.from({ length: 100 }, (_, i) => `item-${i}`)) + ';';
  fs.writeFileSync(path.join(assetsDir, 'main-12345678.js'), rawJs);

  const mw = createStaticAssetMiddleware({ distDir });
  const headers = new Map();
  let statusCode = 200;
  let body = null;
  const res = {
    setHeader: (k, v) => headers.set(k.toLowerCase(), v),
    status(c) { statusCode = c; return this; },
    end(payload) { body = payload ?? null; return this; },
  };
  mw({ method: 'GET', path: '/assets/main-12345678.js', headers: { 'accept-encoding': 'gzip, br' } }, res, () => {
    throw new Error('should not fall through');
  });
  assert.equal(statusCode, 200);
  assert.equal(headers.get('cache-control'), IMMUTABLE_CACHE_CONTROL);
  assert.equal(headers.get('content-encoding'), 'br');
  assert.equal(headers.get('content-type'), 'text/javascript; charset=utf-8');
  assert.equal(zlib.brotliDecompressSync(body).toString('utf8'), rawJs);

  // Path traversal must fall through
  let nextCalled = false;
  mw({ method: 'GET', path: '/assets/../../secret.js', headers: { 'accept-encoding': 'br' } }, res, () => {
    nextCalled = true;
  });
  assert.equal(nextCalled, true);
});
