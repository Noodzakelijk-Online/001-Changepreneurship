import assert from 'node:assert/strict';
import { messages, translate } from '../i18n.js';

for (const locale of ['en', 'nl']) {
  assert.ok(messages[locale]['onboarding.welcome.title']);
  assert.ok(messages[locale]['onboarding.question.problem.question']);
  assert.ok(messages[locale]['onboarding.snapshot.risk.evidence']);
  assert.ok(messages[locale]['insights.confidenceRationale']);
}

assert.equal(translate('nl', 'onboarding.welcome.title'), 'Welkom bij Changepreneurship');
