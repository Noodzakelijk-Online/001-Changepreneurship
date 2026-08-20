export function flattenAssessmentResponses(assessmentData = {}) {
  const flattened = {}

  Object.values(assessmentData).forEach(phaseData => {
    Object.values(phaseData?.responses || {}).forEach(sectionResponses => {
      if (
        !sectionResponses
        || typeof sectionResponses !== 'object'
        || Array.isArray(sectionResponses)
      ) return
      Object.entries(sectionResponses).forEach(([questionId, answer]) => {
        flattened[questionId] = answer
      })
    })
  })

  return flattened
}
