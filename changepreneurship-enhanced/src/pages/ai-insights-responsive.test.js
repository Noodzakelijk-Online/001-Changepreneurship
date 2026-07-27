import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const css = readFileSync(new URL('./AIInsightsPage.css', import.meta.url), 'utf8');

assert.match(css, /@media \(max-width: 768px\)[\s\S]*\.ai7-combined \{[\s\S]*flex-wrap: wrap/);
assert.match(css, /\.ai7-combined \.ai7-divider \{ display: none; \}/);
