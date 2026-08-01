import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./AIInsightsPage.jsx', import.meta.url), 'utf8');
const translations = readFileSync(new URL('../i18n.js', import.meta.url), 'utf8');

assert.match(source, /const ConfidenceSummary/);
assert.match(source, /result\.data\.ai_confidence/);
assert.match(source, /confidence\.rationale/);
assert.match(source, /confidence\.caveats/);
assert.match(source, /useI18n\(\)/);
assert.match(translations, /'insights\.confidenceRationale'/);
assert.match(translations, /'onboarding\.welcome\.title': 'Welkom bij Changepreneurship'/);
