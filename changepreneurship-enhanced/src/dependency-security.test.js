import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import test from 'node:test';

// Follow the actual build-tool dependency, not an unrelated top-level copy.
const require = createRequire(import.meta.url);
const viteRequire = createRequire(require.resolve('vite/package.json'));
const postcssRequire = createRequire(viteRequire.resolve('postcss/package.json'));

test('PostCSS resolves the patched Nano ID release and preserves generated IDs', { timeout: 2000 }, () => {
  assert.equal(postcssRequire('nanoid/package.json').version, '3.3.18');
  const { nanoid } = postcssRequire('nanoid/non-secure');
  assert.equal(nanoid(6).length, 6);
  assert.equal(nanoid(0), '');
  const { customAlphabet, customRandom } = postcssRequire('nanoid');
  assert.equal(customAlphabet('ab', 0)(), '');
  assert.match(customAlphabet('ab', 8)(), /^[ab]{8}$/);
  assert.equal(customRandom('ab', 0, size => new Uint8Array(size))(), '');
  assert.equal(customRandom('ab', 4, size => new Uint8Array(size))(), 'aaaa');
});
