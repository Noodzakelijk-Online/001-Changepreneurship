import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { runInNewContext } from 'node:vm';
import { landingCopy } from './landingCopy.js';

// Exercise the FAQ data actually selected by LandingPage, not an unused copy
// fixture. This is a source-data check, not a rendered/browser acceptance test.
const source = readFileSync(new URL('./LandingPage.jsx', import.meta.url), 'utf8');
const marker = 'const PAGE_COPY = ';
const start = source.indexOf(marker) + marker.length;
const end = source.indexOf('\n};', start);
assert.ok(source.includes(marker) && end > start, 'Expected the actual landing-page copy initializer');
const icons = source.match(/import \{ ([^}]+) \} from 'lucide-react'/)[1].split(',');
const pageCopy = runInNewContext(`(${source.slice(start, end + 2)})`,
  Object.fromEntries(icons.map(name => [name.trim(), null])), { timeout: 1000 });
const backend = readFileSync(new URL('../../../changepreneurship-backend/src/models/credits.py', import.meta.url), 'utf8');
const multiplier = backend.match(/^MARKUP_MULTIPLIER = ([0-9]+\.[0-9]+)$/m)?.[1];
assert.ok(multiplier, 'Pricing copy must be compared with the current backend policy');

function pricing(locale) {
  const copy = { ...pageCopy.en, ...pageCopy[locale], ...(landingCopy[locale] || landingCopy.en) };
  const title = locale === 'nl' ? 'Wat kost het gebruik?' : 'What does it cost?';
  const faq = copy.questions.find(question => question.title === title);
  assert.ok(faq, `Missing ${locale} pricing FAQ`);
  return faq.answer;
}

test('English pricing FAQ discloses the actual attributable token-cost formula and no minimum', () => {
  const answer = pricing('en');
  assert.match(answer, /actual attributable provider-token cost/);
  assert.ok(answer.includes(`× ${multiplier}`));
  assert.match(answer, /no minimum charge per workflow/);
});

test('Dutch pricing FAQ discloses the same backend multiplier without a workflow minimum', () => {
  const answer = pricing('nl');
  assert.match(answer, /werkelijke toerekenbare tokenkosten/);
  assert.ok(answer.includes(`× ${multiplier.replace('.', ',')}`));
  assert.match(answer, /zonder minimumbedrag per workflow/);
});

test('English pricing FAQ requires estimate and maximum-debit review before paid insights', () => {
  const answer = pricing('en');
  assert.match(answer, /Before paid insights run, review the estimate and maximum debit/);
  assert.match(answer, /explicit approval/);
});

test('Dutch pricing FAQ explains the estimate, maximum debit and explicit permission before execution', () => {
  const answer = pricing('nl');
  assert.match(answer, /vooraf de raming en maximale afschrijving/);
  assert.match(answer, /expliciet toestemming voordat betaalde AI-inzichten starten/);
});

test('both locales retain no-subscription and prepaid-credit disclosures without promising universal free AI', () => {
  assert.match(pricing('en'), /not tied to a subscription/);
  assert.match(pricing('nl'), /niet gekoppeld aan een abonnement/);
  for (const locale of ['en', 'nl']) {
    assert.match(pricing(locale), /prepaid credits/);
    assert.doesNotMatch(pricing(locale), /free unlimited|onbeperkt gratis|guaranteed|gegarandeerd/i);
  }
});

test('LandingPage renders the merged FAQ question and answer rather than a separate pricing fixture', () => {
  assert.match(source, /copy\.questions\.map\(\(question, index\)/);
  assert.match(source, /<summary>\{question\.title\}/);
  assert.match(source, /<p>\{question\.answer\}<\/p>/);
});
