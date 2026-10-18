import { areRequiredAssessmentResponsesComplete, isAssessmentQuestionComplete, isAssessmentSaveBlocking } from './assessmentResponseCompletion.js'

export function guidedAdvanceState({ question, response, isSkippedSection = false, isResultsSection = false, isLastQuestion = false, isLastSection = false, canAdvance = true, requireCompleteResponses = false, sections = [], responses = {}, skippedQuestions = [], saveState } = {}) {
  const currentQuestionCanAdvance = isSkippedSection || question?.required === false || isAssessmentQuestionComplete(question, response)
  const requiredResponsesComplete = !requireCompleteResponses || areRequiredAssessmentResponsesComplete({ sections, responses, skippedQuestions })
  const saveBlocksCompletion = requireCompleteResponses && isAssessmentSaveBlocking(saveState)
  const resultsCanAdvance = canAdvance && requiredResponsesComplete && !saveBlocksCompletion
  const finalAction = isResultsSection || (isLastSection && (isLastQuestion || isSkippedSection))
  return {
    requiredResponsesComplete,
    finalAction,
    canContinue: finalAction ? resultsCanAdvance && (isResultsSection || currentQuestionCanAdvance) : currentQuestionCanAdvance,
  }
}

export function visibleQuestions(section, skippedQuestions = []) {
  const skipped = new Set(skippedQuestions)
  return (section?.questions || []).filter(question => !skipped.has(question.id))
}

// A section and its question index are one position. Keeping them together
// prevents a section-change effect from resetting Back to the first question.
export function resolveQuestionIndex(position, sectionId, questionCount) {
  if (position.sectionId !== sectionId || questionCount < 1) return 0
  return Math.min(Math.max(0, position.index), questionCount - 1)
}

export function adjacentSectionPosition(sections, sectionId, direction, skippedQuestions = []) {
  const index = sections.findIndex(section => section.id === sectionId)
  const next = index + direction
  if (index < 0 || next < 0 || next >= sections.length) return null
  const section = sections[next]
  return {
    sectionId: section.id,
    index: direction < 0 ? Math.max(0, visibleQuestions(section, skippedQuestions).length - 1) : 0,
  }
}

export function sectionAnswerSummary(section, responses = {}, skippedQuestions = []) {
  const questions = visibleQuestions(section, skippedQuestions)
  return {
    count: questions.length,
    answered: questions.filter(question => isAssessmentQuestionComplete(question, responses[question.id])).length,
  }
}

export function normalizeRanking(options = [], response = []) {
  if (!Array.isArray(response)) return []
  const sorted = response.some(item => item && typeof item === 'object')
    ? [...response].sort((left, right) => (left?.rank || 0) - (right?.rank || 0))
    : response
  const seen = new Set()
  return sorted.flatMap(item => {
    const value = typeof item === 'object' && item !== null ? item.value : item
    const option = options.find(candidate => candidate.value === value)
    if (!option || seen.has(value)) return []
    seen.add(value)
    return [{ value: option.value, label: option.label, rank: seen.size }]
  })
}

export function moveRankingItem(rankings, from, to) {
  if (from < 0 || to < 0 || from >= rankings.length || to >= rankings.length) return rankings
  const next = [...rankings]
  const [moved] = next.splice(from, 1)
  next.splice(to, 0, moved)
  return next.map((item, index) => ({ ...item, rank: index + 1 }))
}
