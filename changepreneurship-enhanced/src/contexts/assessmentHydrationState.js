export function capturePhaseEditRevisions(revisions) {
  return { ...revisions }
}

export function advancePhaseEditRevision(revisions, phase) {
  const nextRevision = (revisions[phase] || 0) + 1
  revisions[phase] = nextRevision
  return nextRevision
}

export function isPhaseEditRevisionCurrent(revisions, phase, revision) {
  return (revisions[phase] || 0) === revision
}

export function canApplyHydratedPhase({
  currentRevisions,
  phase,
  responseLoadSucceeded = true,
  snapshotRevisions,
}) {
  if (!responseLoadSucceeded) return false
  return (currentRevisions[phase] || 0) === (snapshotRevisions[phase] || 0)
}

export function createAssessmentHydrationState(
  ownerId,
  status = ownerId ? 'loading' : 'idle',
  ownerGenerationKey = ownerId,
) {
  return {
    ownerId: ownerId ?? null,
    ownerGenerationKey: ownerGenerationKey ?? null,
    status,
  }
}

export function isAssessmentHydratedForOwner(
  hydrationState,
  ownerId,
  ownerGenerationKey = ownerId,
) {
  return Boolean(
    ownerId
    && hydrationState?.ownerId === ownerId
    && hydrationState?.ownerGenerationKey === ownerGenerationKey
    && hydrationState?.status === 'ready',
  )
}

export function canEditAssessment({
  hydrationState,
  isAuthenticated,
  ownerId,
  ownerGenerationKey,
}) {
  if (!isAuthenticated) return true
  return isAssessmentHydratedForOwner(
    hydrationState,
    ownerId,
    ownerGenerationKey,
  )
}

export function resolveAssessmentHydrationBatch(loadedPhases = []) {
  const phases = loadedPhases.filter(Boolean)
  if (phases.some(phase => phase.success !== true)) {
    return {
      assessmentIds: {},
      phasePayloads: {},
      success: false,
    }
  }

  const assessmentIds = {}
  const phasePayloads = {}
  phases.forEach(({ assessmentId, payload, phaseId }) => {
    phasePayloads[phaseId] = payload
    if (assessmentId) assessmentIds[phaseId] = assessmentId
  })
  return { assessmentIds, phasePayloads, success: true }
}
