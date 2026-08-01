const EVIDENCE_VALUES = new Set(['customerConversations', 'validated']);
const RUNWAY_VALUES = new Set(['threeToSixMonths', 'sixPlusMonths']);
const TIME_VALUES = new Set(['fiveToFifteenHours', 'fifteenPlusHours']);
const BROAD_AUDIENCE_TERMS = ['everyone', 'all businesses', 'iedereen', 'alle bedrijven'];
export const REGULATED_KEYWORDS = Object.freeze([
  'health', 'medical', 'pharma', 'drug', 'finance', 'financial', 'bank',
  'insurance', 'legal', 'law', 'crypto', 'blockchain', 'weapon', 'defense',
  'nuclear', 'alcohol', 'cannabis', 'cbd', 'gambling', 'child', 'childcare',
  'education children', 'school', 'surveillance', 'biometric', 'gdpr',
  'data broker', 'credit score', 'lending', 'fda', 'hipaa', 'sec',
]);

export function evaluateFoundationAnswers(startingPoint, answers = {}) {
  const problem = String(answers.q_problem || '').trim();
  const who = String(answers.q_who || '').trim();
  const whoLower = who.toLocaleLowerCase();
  const regulatedText = [
    problem,
    who,
    answers.q_regulatory,
    answers.q_fear,
  ].map(value => String(value || '')).join(' ').toLowerCase();

  return {
    hasRunway: RUNWAY_VALUES.has(answers.q_runway),
    hasTime: TIME_VALUES.has(answers.q_time),
    hasEvidence: EVIDENCE_VALUES.has(answers.q_evidence),
    hasProblem: problem.length > 20,
    hasWho: who.length > 15 && !BROAD_AUDIENCE_TERMS.some(term => whoLower.includes(term)),
    isRegulated: startingPoint === 'regulated_high_risk'
      || answers.q_regulatory === 'yes'
      || answers.q_regulatory === 'unsure'
      || REGULATED_KEYWORDS.some(keyword => regulatedText.includes(keyword)),
  };
}
