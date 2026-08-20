import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

import { messages } from '../i18n.js';

const source = readFileSync(new URL('./AIInsightsPage.jsx', import.meta.url), 'utf8');
const fetchReportStart = source.indexOf('const fetchReport = useCallback');
const grantConsentStart = source.indexOf('const grantAiConsent = useCallback');
const fetchReportSource = source.slice(fetchReportStart, grantConsentStart);

assert.ok(fetchReportStart > -1);
assert.ok(grantConsentStart > fetchReportStart);
assert.match(fetchReportSource, /\}, \[navigate, retryStorageKey, sessionToken\]\);/);
assert.doesNotMatch(fetchReportSource, /\[navigate,\s*t\]/);
assert.doesNotMatch(fetchReportSource, /\bt\(/);
assert.match(fetchReportSource, /result\.status === 401/);
assert.match(fetchReportSource, /result\.status === 402 && result\.requiresCredits/);
assert.match(fetchReportSource, /billingUrl: result\.billingUrl \|\| '\/billing'/);
assert.doesNotMatch(fetchReportSource, /401\|unauthorized\|not authenticated\|session/);
assert.match(fetchReportSource, /fallbackKey: 'insights\.error\.fetch'/);
assert.match(fetchReportSource, /fallbackKey: 'insights\.error\.network'/);
assert.match(source, /error\.fallbackKey \? t\(error\.fallbackKey\) : null/);
assert.match(source, /<Link to=\{billingUrl\}>\{t\('insights\.error\.addCredits'\)\}<\/Link>/);

for (const locale of ['en', 'nl']) {
  assert.ok(messages[locale]['insights.error.creditsTitle']);
  assert.ok(messages[locale]['insights.error.creditsRequired']);
  assert.ok(messages[locale]['insights.error.addCredits']);
}
