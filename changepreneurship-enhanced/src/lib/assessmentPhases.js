// Centralized assessment phase metadata and slug mapping
// This avoids duplication across LandingPage, App routing and AssessmentPage logic.

export const PHASES = [
  {
    id: 'self_discovery',
    slug: 'self-discovery-assessment',
    title: 'Self Discovery',
    titleNl: 'Zelfontdekking',
    landingTitle: 'Self-Discovery Assessment',
    duration: '60-90 minutes',
    category: 'Foundation & Strategy'
  },
  {
    id: 'idea_discovery',
    slug: 'idea-discovery',
    title: 'Idea Discovery',
    titleNl: 'Ideeontwikkeling',
    duration: '90-120 minutes',
    category: 'Foundation & Strategy'
  },
  {
    id: 'market_research',
    slug: 'market-research',
    title: 'Market Research',
    titleNl: 'Marktonderzoek',
    duration: '2-3 weeks',
    category: 'Foundation & Strategy'
  },
  {
    id: 'business_pillars',
    slug: 'business-pillars-planning',
    title: 'Business Pillars',
    titleNl: 'Ondernemingspijlers',
    landingTitle: 'Business Pillars Planning',
    duration: '1-2 weeks',
    category: 'Foundation & Strategy'
  },
  {
    id: 'product_concept_testing',
    slug: 'product-concept-testing',
    title: 'Product Concept Testing',
    titleNl: 'Productconcept testen',
    duration: '2-4 weeks',
    category: 'Implementation & Testing'
  },
  {
    id: 'business_development',
    slug: 'business-development',
    title: 'Business Development',
    titleNl: 'Bedrijfsontwikkeling',
    duration: '1-2 weeks',
    category: 'Implementation & Testing'
  },
  {
    id: 'business_prototype_testing',
    slug: 'business-prototype-testing',
    title: 'Business Prototype Testing',
    titleNl: 'Bedrijfsprototype testen',
    duration: '3-6 weeks',
    category: 'Implementation & Testing'
  }
];

const slugMap = PHASES.reduce((acc, p) => { acc[p.slug] = p.id; return acc; }, {});
Object.assign(slugMap, {
  'self-discovery': 'self_discovery',
  'entrepreneur-discovery': 'self_discovery',
  'business-pillars': 'business_pillars'
});
const idToSlug = PHASES.reduce((acc, p) => { acc[p.id] = p.slug; return acc; }, {});
const orderToId = PHASES.reduce((acc, p, i) => { acc[i + 1] = p.id; return acc; }, {});

export const slugToPhaseId = (slug) => slugMap[slug] || null;
export const phaseIdToSlug = (id) => idToSlug[id] || null;
export const phaseNumberToId = (order) => orderToId[Number(order)] || null;
export const phaseIdToAssessmentPath = (id) => {
  const slug = phaseIdToSlug(id);
  return slug ? `/assessment/${slug}` : null;
};

export function resolveActionPath(action, fallback = '/dashboard') {
  if (!action) return fallback;

  const phaseId = action.phase_id || phaseNumberToId(action.phase);
  const phasePath = phaseIdToAssessmentPath(phaseId);
  const type = action.type || action.action_type;
  const rawUrl = action.url || action.link || action.path;

  if ((type === 'CONTINUE_PHASE' || type === 'START_PHASE') && phasePath) {
    return phasePath;
  }
  if (type === 'VALIDATE_PHASE' || type === 'ADD_DIRECT_EVIDENCE' || type === 'ADD_EVIDENCE') {
    return '/evidence-ledger';
  }
  if (rawUrl === '/assessment' && phasePath) {
    return phasePath;
  }
  return rawUrl || phasePath || fallback;
}

export function getPhaseMeta(id) {
  return PHASES.find(p => p.id === id) || null;
}
