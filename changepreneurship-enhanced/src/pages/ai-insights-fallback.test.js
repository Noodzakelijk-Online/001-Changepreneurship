import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./AIInsightsPage.jsx', import.meta.url), 'utf8');
const fallbackGuard = source.indexOf('if (generation?.mode === "fallback")');
const derivedValues = source.indexOf('// ── Derived values');
const reportDashboard = source.slice(derivedValues);

assert.ok(fallbackGuard > -1);
assert.ok(fallbackGuard < derivedValues);
assert.match(
  source.slice(fallbackGuard, derivedValues),
  /return <ErrorState message=\{generation\.message\} onRetry=\{\(\) => fetchReport\(true\)\} \/>;/,
);
assert.ok(!reportDashboard.includes('generation?.mode === "fallback"'));

assert.match(reportDashboard, /Combined Score/);
assert.match(reportDashboard, /<canvas/);
assert.match(reportDashboard, /Business Builder Readiness/);
assert.match(reportDashboard, /AI Consensus/);
