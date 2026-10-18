import { phaseIdToAssessmentPath } from '../lib/assessmentPhases.js'

export function onboardingAnswersComplete(questions, answers) {
  return questions.every(question => {
    const value = answers[question.id]
    if (typeof value !== 'string' || !value.trim()) return false
    return !question.options || question.options.some(option => option.value === value)
  })
}

export function onboardingFallbackPath(startingPoint) {
  const phaseId = startingPoint === 'clear_idea' ? 'idea_discovery'
    : startingPoint === 'side_hustle' ? 'market_research' : 'self_discovery'
  return phaseIdToAssessmentPath(phaseId)
}

export function onboardingAnswerLabel(question, value, translate) {
  const option = question.options?.find(item => item.value === value)
  return option ? translate(option.labelKey) : String(value || '')
}
