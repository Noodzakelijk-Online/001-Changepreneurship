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
const approvalView = page.slice(page.indexOf('export const CostApprovalState'), page.indexOf('const ConfidenceSummary'));
assert.match(approvalView, /reviewAiUsageQuote\(quote, locale\)/);
assert.match(approvalView, /const canApprove = reviewed\.valid && balanceSufficient && monthlyCapSufficient/);
assert.match(approvalView, /quote\?\.blocked_by_per_action_cap === false/);
assert.match(approvalView, /reviewed\.maximumPrice \?\? unavailable/);
assert.match(approvalView, /!reviewed\.valid && <p role="alert"/);
assert.doesNotMatch(approvalView, /Intl\.NumberFormat|rgba\(255,255,255|color: ['"]#fff['"]/);
assert.equal(messages.en['insights.cost.capBlocked'], 'This estimate exceeds your per-action spending cap. Review your spending settings or cancel.');
assert.equal(messages.nl['insights.cost.capBlocked'], 'Deze schatting overschrijdt je uitgavenlimiet per actie. Bekijk je uitgaveninstellingen of annuleer.');
assert.doesNotMatch(messages.en['insights.cost.capBlocked'], /lower the cap/i);
assert.doesNotMatch(messages.nl['insights.cost.capBlocked'], /verlaag|verhoog/i);
assert.match(approvalView, /monthlyCapSufficient \? 'insights\.error\.addCredits' : 'insights\.cost\.reviewCreditsAndLimits'/);
assert.equal(messages.en['insights.cost.reviewCreditsAndLimits'], 'Review credits and limits');
assert.equal(messages.nl['insights.cost.reviewCreditsAndLimits'], 'Bekijk credits en limieten');

for (const locale of ['en', 'nl']) {
  for (const key of [
    'insights.cost.title',
    'insights.cost.maxCredits',
    'insights.cost.maxPrice',
    'insights.cost.unavailableValue',
    'insights.cost.unavailable',
    'insights.cost.reviewCreditsAndLimits',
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
