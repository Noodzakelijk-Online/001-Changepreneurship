import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import test from 'node:test';
import { readFileSync } from 'node:fs';

// Follow the actual build-tool dependency, not an unrelated top-level copy.
const require = createRequire(import.meta.url);

test('PostCSS resolves the patched Nano ID release and preserves generated IDs', { timeout: 2000 }, () => {
  // Missing build dependencies must not prevent independent source-policy
  // assertions below from registering. This test still requires the real graph.
  const viteRequire = createRequire(require.resolve('vite/package.json'));
  const postcssRequire = createRequire(viteRequire.resolve('postcss/package.json'));
  assert.equal(postcssRequire('nanoid/package.json').version, '3.3.20');
  const { nanoid } = postcssRequire('nanoid/non-secure');
  assert.equal(nanoid(6).length, 6);
  assert.equal(nanoid(0), '');
  const { customAlphabet, customRandom } = postcssRequire('nanoid');
  assert.equal(customAlphabet('ab', 0)(), '');
  assert.match(customAlphabet('ab', 8)(), /^[ab]{8}$/);
  assert.equal(customRandom('ab', 0, size => new Uint8Array(size))(), '');
  assert.equal(customRandom('ab', 4, size => new Uint8Array(size))(), 'aaaa');
});

test('release-age waivers remain limited to Robert-approved exact stable versions', () => {
  const workspace = readFileSync(new URL('../pnpm-workspace.yaml', import.meta.url), 'utf8');
  const block = workspace.match(/^minimumReleaseAgeExclude:\s*\n((?:[ \t]+[^\n]*\n)*)/m);
  assert.ok(block, 'explicit reviewed exclusions must remain inspectable');
  const exclusions = [...block[1].matchAll(/^\s+-\s+(\S+)\s*$/gm)].map(([, value]) => value).sort();
  assert.deepEqual(exclusions, [
    "'@hookform/resolvers@7.0.20'",
    "'@types/react@19.3.4'",
    'lucide-react@1.92.0',
    'react-resizable-panels@4.14.7',
    'react-router@8.5.0',
    'tw-animate-css@1.5.0',
    'vite@8.4.4',
  ]);
  assert.doesNotMatch(workspace, /^minimumReleaseAge:\s*0\s*$/m, 'do not disable the default age guard globally');
});
