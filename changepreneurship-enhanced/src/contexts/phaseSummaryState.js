export const PHASE_SUMMARY_UNAVAILABLE_MESSAGE =
  'Your phase is saved, but its insights are temporarily unavailable. You can continue safely.'
export const PHASE_COMPLETION_UNCONFIRMED_MESSAGE =
  'The server did not confirm phase completion. Your answers remain here; close this message and try again.'

function isUsablePhaseSummary(summary) {
  return Boolean(
    summary
    && typeof summary === 'object'
    && !Array.isArray(summary)
    && Number.isFinite(summary.score)
    && typeof summary.headline === 'string'
    && summary.headline.trim()
    && typeof summary.summary === 'string'
    && summary.summary.trim(),
  )
}

export function resolvePhaseSummaryResult(result) {
  const summary = result?.success ? result.data?.summary : null
  if (isUsablePhaseSummary(summary)) {
    return { data: summary, error: null }
  }
  return { data: null, error: PHASE_SUMMARY_UNAVAILABLE_MESSAGE }
}

export function resolveCanonicalPhaseCompletion(result) {
  const assessment = result?.success ? result.data?.assessment : null
  if (assessment?.is_completed === true) {
    return { success: true, assessment, error: null }
  }
  return {
    success: false,
    assessment: null,
    error: PHASE_COMPLETION_UNCONFIRMED_MESSAGE,
  }
}

export function buildCanonicalAssessmentPhasePatch(assessment) {
  const numericProgress = Number(assessment?.progress_percentage)
  const progress = Number.isFinite(numericProgress)
    ? Math.max(0, Math.min(100, Math.round(numericProgress)))
    : 0
  const completed = assessment?.is_completed === true

  return {
    assessmentId: assessment?.id ?? null,
    progress,
    completed,
    startedAt: assessment?.started_at ?? null,
    completedAt: completed ? assessment?.completed_at ?? null : null,
  }
}
