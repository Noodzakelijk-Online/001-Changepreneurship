import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

const source = await readFile(new URL('./MVPActionReviewPage.jsx', import.meta.url), 'utf8');

test('MVP action review reads canonical actions and routes approval to full review', () => {
  assert.match(source, /\/v1\/actions\/history/);
  assert.match(source, /to=\{actionReviewPath\(currentAction\)\}/);
  assert.doesNotMatch(source, /\/v1\/actions\/\$\{actionId\}\/approve/);
  assert.match(source, /canonicalResult\.data\?\.history/);
  assert.match(source, /\/mvp\/actions\?per_page=20/);
  assert.match(source, /legacy_history\?\.actions/);
  assert.match(source, /Archived action history/);
  assert.match(source, /not editable or executable/);
  assert.doesNotMatch(source, /\/mvp\/actions\/\$\{actionId\}\/(approve|reject|cancel|edit)/);
  assert.doesNotMatch(source, /execute-mock/);
});

test('MVP action review scopes fallback actions to the active venture', () => {
  assert.match(source, /action\.action_data\?\.mvp_venture_id === journeyState\.venture\.id/);
  assert.match(source, /useActionReview\(currentAction\)/);
  assert.match(source, /\['PROPOSED', 'REVIEWED'\]\.includes\(currentAction\.approval_status\)/);
});

test('founder journey view avoids raw engine diagnostics and developer-only JSON', () => {
  assert.match(source, /A clear next step for your venture/);
  assert.doesNotMatch(source, /Raw journey state|JsonBlock|Founder type:|Survival risk:/);
  assert.doesNotMatch(source, /journeyState\?\.decision|journeyState\?\.founder_type|mvp_completeness/);
});
