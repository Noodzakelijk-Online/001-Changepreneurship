import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

import { messages } from '../i18n.js';

const source = readFileSync(new URL('./AIInsightsPage.jsx', import.meta.url), 'utf8');
const fetchReportStart = source.indexOf('const fetchReport = useCallback');
const grantConsentStart = source.indexOf('const grantAiConsent = useCallback');
const fetchReportSource = source.slice(fetchReportStart, grantConsentStart);

assert.ok(fetchReportStart > -1);
assert.ok(grantConsentStart > fetchReportStart);
assert.match(fetchReportSource, /\}, \[navigate, retryStorageKey, sessionToken, reportRequestGate\]\);/);
assert.doesNotMatch(fetchReportSource, /\[navigate,\s*t\]/);
assert.doesNotMatch(fetchReportSource, /\bt\(/);
assert.match(fetchReportSource, /result\.status === 401/);
assert.match(fetchReportSource, /result\.status === 402 && result\.requiresCredits/);
assert.match(fetchReportSource, /billingUrl: result\.billingUrl \|\| '\/billing'/);
assert.doesNotMatch(fetchReportSource, /401\|unauthorized\|not authenticated\|session/);
assert.match(fetchReportSource, /fallbackKey: 'insights\.error\.fetch'/);
assert.match(fetchReportSource, /fallbackKey: 'insights\.error\.network'/);
assert.match(source, /message=\{error\.fallbackKey \? t\(error\.fallbackKey\) : error\.message\}/);
assert.match(source, /const \[loading, setLoading\]\s*= useState\(false\)/);
assert.match(source, /if \(!hasRequested && !error\) return <RequestAnalysisState onRequest=\{\(\) => fetchReport\(false\)\}/);
assert.match(fetchReportSource, /setHasRequested\(true\)/);
assert.match(source, /<Link to=\{billingUrl\}>\{t\(requiresCredits \? 'insights\.error\.addCredits' : 'insights\.cost\.billingSettings'\)\}<\/Link>/);

for (const locale of ['en', 'nl']) {
  assert.ok(messages[locale]['insights.error.creditsTitle']);
  assert.ok(messages[locale]['insights.error.creditsRequired']);
  assert.ok(messages[locale]['insights.error.addCredits']);
}
