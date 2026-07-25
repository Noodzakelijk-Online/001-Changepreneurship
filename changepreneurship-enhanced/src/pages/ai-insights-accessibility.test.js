import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./AIInsightsPage.jsx', import.meta.url), 'utf8');

assert.ok(!source.includes('<div className="ai7-pane-head" onClick'));
assert.match(source, /<button[\s\S]*aria-expanded=\{expandedPane === "ent"\}/);
assert.match(source, /<button[\s\S]*aria-expanded=\{expandedPane === "ven"\}/);
