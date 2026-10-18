import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

import { messages } from '../i18n.js';

const page = readFileSync(new URL('./AIInsightsPage.jsx', import.meta.url), 'utf8');
const api = readFileSync(new URL('../services/api.js', import.meta.url), 'utf8');
const backend = readFileSync(
  new URL('../../../changepreneurship-backend/src/routes/ai_routes.py', import.meta.url),
  'utf8',
);

assert.match(page, /result\.status === 428 && result\.data\?\.approval_required/);
assert.match(page, /onClick=\{onApprove\} disabled=\{!canApprove\}/);
assert.match(page, /onApprove=\{approveCostQuote\}/);
assert.match(page, /apiService\.getInsightsReport\(forceRefresh, approvalToken\)/);
assert.match(api, /body\.approved = true/);
assert.match(api, /body\.approval_token = approvalToken/);
assert.match(backend, /approved is not True/);
assert.match(backend, /AI_USAGE_APPROVAL_REQUIRED/);
assert.match(backend, /SpendingCapService\(\)\.check_per_action_cap/);
assert.match(page, /insights\.cost\.manualAlternativeAction/);
assert.match(page, /<Link to="\/dashboard">\{t\('insights\.cost\.manualAlternativeAction'\)\}<\/Link>/);

for (const locale of ['en', 'nl']) {
  for (const key of [
    'insights.cost.title',
    'insights.cost.maxCredits',
    'insights.cost.maxPrice',
    'insights.cost.refundNote',
    'insights.cost.approve',
    'insights.cost.cancel',
    'insights.cost.manualAlternativeTitle',
    'insights.cost.manualAlternativeDescription',
    'insights.cost.manualAlternativeAction',
  ]) {
    assert.ok(messages[locale][key], `${locale} is missing ${key}`);
  }
}
