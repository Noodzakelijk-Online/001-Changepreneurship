import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./VersionHistoryDrawer.jsx', import.meta.url), 'utf8');

assert.ok(!source.includes('toLocaleDateString(undefined'));
assert.ok(!source.includes('toLocaleTimeString(undefined'));
assert.match(source, /toLocaleDateString\('en-GB'/);
assert.match(source, /toLocaleTimeString\('en-GB'/);
