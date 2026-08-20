const EVIDENCE_VALUES = new Set(['customerConversations', 'validated']);
const RUNWAY_VALUES = new Set(['threeToSixMonths', 'sixPlusMonths']);
const TIME_VALUES = new Set(['fiveToFifteenHours', 'fifteenPlusHours']);
const BROAD_AUDIENCE_TERMS = ['everyone', 'all businesses', 'iedereen', 'alle bedrijven'];
export const REGULATED_KEYWORDS = Object.freeze([
  'legal', 'law', 'lawyer', 'lawyers', 'attorney', 'litigation', 'contract',
  'intellectual property', 'employment law', 'paralegal', 'solicitor',
  'barrister', 'court', 'arbitration',
  'health', 'healthcare', 'medical', 'clinical', 'diagnosis', 'treatment',
  'therapy', 'pharma', 'pharmaceutical', 'pharmaceuticals', 'drug', 'drugs',
  'medicine', 'hospital', 'patient', 'mental health', 'wellness', 'nursing',
  'dentist', 'surgeon', 'prescription', 'fda', 'hipaa', 'ce marking',
  'surveillance', 'biometric', 'biometrics', 'gdpr', 'data broker',
  'finance', 'financial', 'bank', 'banks', 'banking', 'investment', 'trading',
  'broker', 'lending', 'credit', 'credit score', 'loan', 'mortgage',
  'insurance', 'cryptocurrency', 'crypto', 'blockchain', 'blockchain token',
  'defi', 'wallet', 'payment', 'payments', 'money transmission', 'fx', 'forex',
  'securities', 'sec filing', 'sec regulation', 'sec compliance',
  'sec reporting', 'sec registration', 'sec enforcement',
  'securities and exchange commission', 'fca', 'mifid', 'aml', 'kyc',
  'regulated financial',
  'employment', 'hr software', 'hiring', 'recruitment', 'payroll', 'patent',
  'trademark', 'copyright', 'licensing', 'ip rights', 'non-compete',
  'non-disclosure',
  'safety critical', 'aerospace', 'aviation', 'automotive', 'self-driving',
  'autonomous vehicle', 'nuclear', 'industrial safety', 'construction safety',
  'fire safety', 'electrical safety', 'weapon', 'weapons', 'defense',
  'military', 'explosive', 'pyrotechnic',
  'child', 'children', 'childcare', 'education children', 'school', 'schools',
  'public school',
  'government', 'public sector', 'council', 'nhs', 'government contract',
  'procurement', 'g-cloud', 'public service', 'public services', 'ministry', 'department',
  'local authority', 'tender',
  'alcohol', 'cannabis', 'cbd', 'gambling', 'food',
  'zorg', 'gezondheid', 'gezondheidszorg', 'medisch', 'medische', 'farmacie',
  'farmaceutisch', 'farmaceutische', 'geneesmiddel', 'geneesmiddelen',
  'financiën', 'financien', 'financieel', 'financiële', 'financiele',
  'bankieren', 'verzekering', 'verzekeringen', 'juridisch', 'juridische',
  'advocaat', 'advocaten', 'wapen', 'wapens', 'defensie', 'kind', 'kinderen',
  'onderwijs', 'scholen', 'gegevensprivacy', 'gegevensmakelaar',
  'biometrisch', 'biometrische', 'krediet', 'lening', 'leningen', 'voedsel',
  'gokken', 'kansspel', 'kansspelen', 'overheid', 'publieke sector',
]);

const normalizeTokens = value => String(value || '')
  .normalize('NFKC')
  .toLowerCase()
  .match(/[\p{L}\p{N}]+/gu)
  ?.join(' ') || '';

const containsSecAcronym = value => String(value || '')
  .normalize('NFKC')
  .match(/[\p{L}\p{N}]+/gu)
  ?.includes('SEC') || false;

const IRREGULAR_PLURALS = Object.freeze({
  child: 'children',
  diagnosis: 'diagnoses',
});

function normalizedPhraseVariants(value) {
  const normalized = normalizeTokens(value);
  if (!normalized) return [];
  const words = normalized.split(' ');
  const last = words.at(-1);
  let plural = IRREGULAR_PLURALS[last];
  if (!plural && !last.endsWith('s')) {
    if (last.length > 1 && last.endsWith('y') && !'aeiou'.includes(last.at(-2))) {
      plural = `${last.slice(0, -1)}ies`;
    } else if (/(?:x|z|ch|sh)$/.test(last)) {
      plural = `${last}es`;
    } else {
      plural = `${last}s`;
    }
  }
  return plural && plural !== last
    ? [normalized, [...words.slice(0, -1), plural].join(' ')]
    : [normalized];
}

const REGULATED_PHRASES = REGULATED_KEYWORDS.flatMap(normalizedPhraseVariants);
const BROAD_AUDIENCE_PHRASES = BROAD_AUDIENCE_TERMS.map(normalizeTokens);

function containsNormalizedPhrase(value, phrases) {
  const text = ` ${normalizeTokens(value)} `;
  return phrases.some(phrase => text.includes(` ${phrase} `));
}

export function evaluateFoundationAnswers(startingPoint, answers = {}) {
  const problem = String(answers.q_problem || '').trim();
  const who = String(answers.q_who || '').trim();
  const regulatedText = [
    problem,
    who,
    answers.q_regulatory,
    answers.q_fear,
  ].map(value => String(value || '')).join(' ');

  return {
    hasRunway: RUNWAY_VALUES.has(answers.q_runway),
    hasTime: TIME_VALUES.has(answers.q_time),
    hasEvidence: EVIDENCE_VALUES.has(answers.q_evidence),
    hasProblem: Array.from(problem).length >= 20,
    hasWho: Array.from(who).length >= 15
      && !containsNormalizedPhrase(who, BROAD_AUDIENCE_PHRASES),
    isRegulated: startingPoint === 'regulated_high_risk'
      || answers.q_regulatory === 'yes'
      || answers.q_regulatory === 'unsure'
      || containsSecAcronym(regulatedText)
      || containsNormalizedPhrase(regulatedText, REGULATED_PHRASES),
  };
}
