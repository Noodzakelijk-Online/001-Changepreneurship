import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./AIInsightsPage.jsx', import.meta.url), 'utf8');

assert.match(
  source,
  /const ConsentRequiredState = \(\{ onGrant, granting, error \}\)/,
  'the consent state should receive its mutation error',
);
assert.match(
  source,
  /role="alert"[\s\S]*?<span>\{errorMessage\}<\/span>/,
  'the consent mutation error should be visible and announced',
);
assert.match(
  source,
  /if \(res\.success\)[\s\S]*?else \{[\s\S]*?setConsentError\(\{[\s\S]*?res\.error \|\| res\.data\?\.error/,
  'unsuccessful consent responses should expose the API error',
);
assert.match(
  source,
  /catch \(err\) \{[\s\S]*?setConsentError\(\{[\s\S]*?fallbackKey: 'insights\.error\.network'/,
  'thrown consent failures should expose a localized network fallback',
);
assert.match(
  source,
  /<ConsentRequiredState[\s\S]*?error=\{consentError\}/,
  'the page should pass the consent mutation error to the visible state',
);
assert.match(
  source,
  /<Button aria-busy=\{granting\} className="min-h-11" onClick=\{onGrant\} disabled=\{granting\}/,
  'the consent grant action should preserve a mobile-friendly target size',
);
assert.match(
  source,
  /t\(granting \? 'insights\.consent\.enabling' : 'insights\.consent\.enable'\)/,
  'the consent grant action should announce its pending state',
);
assert.match(
  source,
  /<Button asChild className="min-h-11" variant="ghost"[\s\S]*?<Link to="\/consent-settings">/,
  'the privacy action should be a single accessible link target',
);
