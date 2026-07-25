import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const modal = readFileSync(new URL('./AuthModal.jsx', import.meta.url), 'utf8');
const landing = readFileSync(new URL('../LandingPage.jsx', import.meta.url), 'utf8');

assert.match(modal, /event\.key === ['"]Escape['"]/);
assert.match(modal, /document\.addEventListener\(['"]keydown['"]/);
assert.match(modal, /document\.removeEventListener\(['"]keydown['"]/);
assert.match(landing, /<AuthModal[\s\S]*initialMode=\{authModalMode\}/);
