import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  evaluateFoundationAnswers,
  REGULATED_KEYWORDS,
} from './onboardingClassification.js';

const dutchFreeText = {
  q_problem: 'Een platform voor medische adviezen aan jonge kinderen.',
  q_who: 'Alle ouders met jonge kinderen in Nederland',
  q_evidence: 'customerConversations',
  q_runway: 'threeToSixMonths',
  q_time: 'fiveToFifteenHours',
  q_regulatory: 'yes',
};

assert.deepEqual(evaluateFoundationAnswers('clear_idea', dutchFreeText), {
  hasRunway: true,
  hasTime: true,
  hasEvidence: true,
  hasProblem: true,
  hasWho: true,
  isRegulated: true,
});

assert.equal(
  evaluateFoundationAnswers('clear_idea', { ...dutchFreeText, q_regulatory: 'unsure' }).isRegulated,
  true,
);
assert.equal(
  evaluateFoundationAnswers('clear_idea', { ...dutchFreeText, q_regulatory: 'no' }).isRegulated,
  false,
);
assert.equal(
  evaluateFoundationAnswers('clear_idea', {
    ...dutchFreeText,
    q_problem: 'A medical diagnosis assistant for independent clinics.',
    q_regulatory: 'no',
  }).isRegulated,
  true,
);
assert.equal(
  evaluateFoundationAnswers('clear_idea', {
    ...dutchFreeText,
    q_problem: 'A marketplace for weapon component suppliers.',
    q_regulatory: 'no',
  }).isRegulated,
  true,
);
assert.equal(
  evaluateFoundationAnswers('clear_idea', { ...dutchFreeText, q_evidence: 'geen bewijs' }).hasEvidence,
  false,
);
assert.equal(
  evaluateFoundationAnswers('clear_idea', { ...dutchFreeText, q_runway: 'zes maanden' }).hasRunway,
  false,
);

const backendSource = readFileSync(
  new URL('../../../changepreneurship-backend/src/services/first_snapshot_service.py', import.meta.url),
  'utf8',
);
const backendKeywordBlock = backendSource.match(
  /_REGULATED_KEYWORDS = \(([\s\S]*?)\n\)/,
);
assert.ok(backendKeywordBlock, 'backend regulated keyword contract must remain discoverable');
const backendKeywords = [...backendKeywordBlock[1].matchAll(/'([^']+)'/g)]
  .map(match => match[1]);
assert.deepEqual(REGULATED_KEYWORDS, backendKeywords);
