const MACRO_DIMENSION_LABELS = {
  evidence_discipline: 'Evidence and validation',
  evidence_level: 'Evidence strength',
  financial_readiness: 'Financial foundations',
  financial_runway: 'Financial runway',
  founder_idea_fit: 'Your fit with the idea',
  intended_actions: 'Planned actions',
  market_validity: 'Market evidence',
  motivation_type: 'What drives you',
  personal_readiness: 'Personal capacity',
  risk_tolerance: 'Risk and commitments',
  skills_experience: 'Skills and experience',
  support_network: 'Support network',
  time_capacity: 'Time available',
  venture_goal_type: 'Venture goals',
  venture_risk_level: 'Venture risk',
  funding_model_preference: 'Funding approach',
};

export function macroDimensionLabel(dimension) {
  if (typeof dimension !== 'string') return null;
  return MACRO_DIMENSION_LABELS[dimension] || null;
}
