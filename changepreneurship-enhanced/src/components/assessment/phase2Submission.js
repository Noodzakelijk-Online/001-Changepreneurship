export function flattenPhase2Responses(responses = {}) {
  return Object.values(responses).reduce((flattened, sectionResponses) => (
    sectionResponses && typeof sectionResponses === 'object' && !Array.isArray(sectionResponses)
      ? { ...flattened, ...sectionResponses }
      : flattened
  ), {})
}

export function buildPhase2Submission(responses) {
  return { responses: flattenPhase2Responses(responses) }
}

const STRATEGIC_PHASE2_FIELDS = {
  'problem-experiences': 'problem_defined',
  'target-customer': 'target_user_description',
  'value-proposition': 'value_prop_clear',
}

function hasValue(value) {
  if (typeof value === 'string') return value.trim().length > 0
  if (Array.isArray(value)) return value.length > 0
  return value !== undefined && value !== null
}

export function getPhase2StrategicChanges(previousResponses, currentResponses) {
  const before = flattenPhase2Responses(previousResponses)
  const after = flattenPhase2Responses(currentResponses)

  return Object.entries(STRATEGIC_PHASE2_FIELDS)
    .filter(([questionId]) => (
      hasValue(before[questionId])
      && hasValue(after[questionId])
      && JSON.stringify(before[questionId]) !== JSON.stringify(after[questionId])
    ))
    .map(([questionId, field]) => ({
      field,
      old_value: before[questionId],
      new_value: after[questionId],
    }))
}
