export function hasAssessmentResponse(value) {
  if (value === null || value === undefined) return false
  if (typeof value === 'string') {
    const normalized = value.trim()
    return normalized.length > 0 && normalized !== 'None' && normalized !== 'null'
  }
  if (Array.isArray(value)) return value.some(hasAssessmentResponse)
  if (typeof value === 'object') {
    return Object.values(value).some(hasAssessmentResponse)
  }
  return true
}

export function isAssessmentQuestionComplete(question = {}, value) {
  if (question.type === 'matrix') {
    return (question.rows || []).length > 0
      && (question.columns || []).length > 0
      && question.rows.every(row => (
        question.columns.every(column => hasAssessmentResponse(value?.[row.id]?.[column.id]))
      ))
  }

  if (question.type === 'multiple-scale') {
    return (question.areas || []).length > 0
      && question.areas.every(area => hasAssessmentResponse(value?.[area]))
  }

  if (question.type === 'resource-planning' || question.type === 'stakeholder-map') {
    return (question.categories || []).length > 0
      && question.categories.every(category => hasAssessmentResponse(value?.[category.id]))
  }

  if (question.type === 'customer-segments' || question.type === 'competitor-analysis') {
    if (!Array.isArray(value)) return false
    const entered = value.filter(entry => hasAssessmentResponse(entry))
    return entered.length > 0 && entered.every(entry => (
      hasAssessmentResponse(entry?.title) && hasAssessmentResponse(entry?.description)
    ))
  }

  return hasAssessmentResponse(value)
}

export function areRequiredAssessmentResponsesComplete({
  sections = [],
  responses = {},
  skippedQuestions = [],
} = {}) {
  const skipped = new Set(skippedQuestions)

  return sections.every(section => (
    (section.questions || []).every(question => (
      question.required === false
      || skipped.has(question.id)
      || isAssessmentQuestionComplete(question, responses[section.id]?.[question.id])
    ))
  ))
}

export function isAssessmentSaveBlocking(saveState) {
  return saveState?.status === 'saving' || saveState?.status === 'error'
}
