import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./AuthContext.jsx', import.meta.url), 'utf8');

assert.ok(!source.includes('BYPASS_AUTH'));
assert.ok(!source.includes('demo@changepreneurship.com'));
