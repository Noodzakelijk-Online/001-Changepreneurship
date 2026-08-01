import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  evaluateFoundationAnswers,
  REGULATED_KEYWORDS,
} from './onboardingClassification.js';

const regulatoryCases = JSON.parse(readFileSync(
  new URL('./onboarding-regulatory-cases.json', import.meta.url),
  'utf8',
));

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
  true,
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
for (const keyword of REGULATED_KEYWORDS) {
  assert.equal(
    evaluateFoundationAnswers('clear_idea', {
      q_problem: `A ${keyword} workflow for independent product teams.`,
      q_who: 'Independent product teams seeking workflow support',
      q_regulatory: 'no',
    }).isRegulated,
    true,
    keyword,
  );
}

for (const { id, text, expected } of regulatoryCases) {
  assert.equal(
    evaluateFoundationAnswers('clear_idea', {
      q_problem: text,
      q_who: 'Independent product teams seeking workflow support',
      q_regulatory: 'no',
    }).isRegulated,
    expected,
    id,
  );
}
assert.equal(
  evaluateFoundationAnswers('clear_idea', {
    q_problem: 'Medical workflow support for multiple diagnoses.',
    q_who: 'Independent product teams seeking workflow support',
    q_regulatory: 'no',
  }).isRegulated,
  true,
  'irregular-plural',
);

for (const classificationCase of [
  ['problem-exact-minimum', '12345678901234567890', 'Independent product teams', true, true],
  ['problem-below-minimum', '1234567890123456789', 'Independent product teams', false, true],
  ['problem-unicode-exact-minimum', '🚀'.repeat(20), 'Independent product teams', true, true],
  ['audience-exact-minimum', 'A recurring workflow problem affecting product teams.', '123456789012345', true, true],
  ['audience-below-minimum', 'A recurring workflow problem affecting product teams.', '12345678901234', true, false],
  ['english-specific', 'A recurring workflow problem affecting product teams.', 'Small businesses in Riyadh', true, true],
  ['english-broad', 'A recurring workflow problem affecting product teams.', 'All businesses worldwide', true, false],
  ['dutch-specific', 'A recurring workflow problem affecting product teams.', 'Smalle bedrijven in Utrecht', true, true],
  ['dutch-broad', 'A recurring workflow problem affecting product teams.', 'Alle bedrijven wereldwijd', true, false],
]) {
  const [id, problem, audience, expectedHasProblem, expectedHasWho] = classificationCase;
  const result = evaluateFoundationAnswers('clear_idea', {
    q_problem: problem,
    q_who: audience,
    q_regulatory: 'no',
  });
  assert.equal(result.hasProblem, expectedHasProblem, id);
  assert.equal(result.hasWho, expectedHasWho, id);
}
assert.equal(
  evaluateFoundationAnswers('clear_idea', { ...dutchFreeText, q_evidence: 'geen bewijs' }).hasEvidence,
  false,
);
assert.equal(
  evaluateFoundationAnswers('clear_idea', { ...dutchFreeText, q_runway: 'zes maanden' }).hasRunway,
  false,
);
