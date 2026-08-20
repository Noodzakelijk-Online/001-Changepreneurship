export function assessmentResponseType(answer) {
  if (Array.isArray(answer)) return 'structured-list'
  if (answer !== null && typeof answer === 'object') return 'structured-object'
  if (typeof answer === 'number') return 'scale'
  if (typeof answer === 'boolean') return 'boolean'
  return 'text'
}

export function buildAssessmentResponseWirePayload({
  questionId,
  answer,
  section,
}) {
  return {
    question_id: questionId,
    response_value: answer,
    section_id: section,
    response_type: assessmentResponseType(answer),
    question_text: `Question ${questionId}`,
  }
}
