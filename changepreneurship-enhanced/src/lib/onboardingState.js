import apiService from '../services/api.js'

export const ONBOARDING_STATUS = Object.freeze({
  COMPLETE: 'complete',
  INCOMPLETE: 'incomplete',
  UNKNOWN: 'unknown',
})

export const VENTURE_PROGRESS_STATUS = Object.freeze({
  EXISTS: 'exists',
  NONE: 'none',
  UNKNOWN: 'unknown',
})

export function onboardingStatusFromResult(result) {
  if (!result?.success) return ONBOARDING_STATUS.UNKNOWN
  if (result.data?.completed === true) return ONBOARDING_STATUS.COMPLETE
  if (result.data?.completed === false) return ONBOARDING_STATUS.INCOMPLETE
  return ONBOARDING_STATUS.UNKNOWN
}

export function ventureProgressStatusFromResult(result) {
  if (!result?.success) return VENTURE_PROGRESS_STATUS.UNKNOWN
  const gates = result.data?.phase_gates
  if (!gates || typeof gates !== 'object' || Array.isArray(gates)) {
    return VENTURE_PROGRESS_STATUS.UNKNOWN
  }
  const values = Object.values(gates)
  if (
    values.length === 0
    || values.some(gate => !gate || !['NOT_STARTED', 'BLOCKED', 'IN_PROGRESS', 'DRAFT_COMPLETE', 'VALIDATED_COMPLETE', 'STALE', 'COMPLETED'].includes(gate.status))
  ) {
    return VENTURE_PROGRESS_STATUS.UNKNOWN
  }
  // Future stages are BLOCKED for a brand-new account. A lock is not progress.
  // Keep existing assessments (including subsequently blocked ones) out of re-intake.
  return values.some(gate => gate.assessment_id != null
    || ['IN_PROGRESS', 'DRAFT_COMPLETE', 'VALIDATED_COMPLETE', 'STALE', 'COMPLETED'].includes(gate.status))
    ? VENTURE_PROGRESS_STATUS.EXISTS
    : VENTURE_PROGRESS_STATUS.NONE
}

export async function loadOnboardingStatus(
  request = endpoint => apiService.request(endpoint),
) {
  try {
    const onboardingStatus = onboardingStatusFromResult(
      await request('/v1/onboarding/state'),
    )
    if (onboardingStatus !== ONBOARDING_STATUS.INCOMPLETE) {
      return onboardingStatus
    }

    const progressStatus = ventureProgressStatusFromResult(
      await request('/v1/venture/state'),
    )
    if (progressStatus === VENTURE_PROGRESS_STATUS.EXISTS) {
      return ONBOARDING_STATUS.COMPLETE
    }
    if (progressStatus === VENTURE_PROGRESS_STATUS.NONE) {
      return ONBOARDING_STATUS.INCOMPLETE
    }
    return ONBOARDING_STATUS.UNKNOWN
  } catch {
    return ONBOARDING_STATUS.UNKNOWN
  }
}
