import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./AIInsightsPage.jsx', import.meta.url), 'utf8');
const fetchReportStart = source.indexOf('const fetchReport = useCallback');
const grantConsentStart = source.indexOf('const grantAiConsent = useCallback');
const fetchReportSource = source.slice(fetchReportStart, grantConsentStart);

assert.ok(fetchReportStart > -1);
assert.ok(grantConsentStart > fetchReportStart);
assert.match(fetchReportSource, /\}, \[navigate\]\);/);
assert.doesNotMatch(fetchReportSource, /\[navigate,\s*t\]/);
assert.doesNotMatch(fetchReportSource, /\bt\(/);
assert.match(fetchReportSource, /result\.status === 401/);
assert.doesNotMatch(fetchReportSource, /401\|unauthorized\|not authenticated\|session/);
assert.match(fetchReportSource, /fallbackKey: 'insights\.error\.fetch'/);
assert.match(fetchReportSource, /fallbackKey: 'insights\.error\.network'/);
assert.match(source, /message=\{error\.message \|\| t\(error\.fallbackKey\)\}/);
