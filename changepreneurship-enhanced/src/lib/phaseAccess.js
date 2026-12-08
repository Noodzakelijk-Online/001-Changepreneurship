/**
 * phaseAccess.js — centralized frontend phase lock/unlock decisions.
 *
 * Single source of truth: all phase navigation must go through these helpers.
 * Never use localStorage, URL params, or assessment progress as the unlock authority.
 * Always use VentureState phase_gates (from useVentureState()).
 */
import { PHASES } from './assessmentPhases.js'

export const PHASE_ORDER = [
  'self_discovery',
  'idea_discovery',
  'market_research',
  'business_pillars',
  'product_concept_testing',
  'business_development',
  'business_prototype_testing',
]

export function getPhaseGate(phaseGates, phaseId) {
  return phaseGates?.[phaseId] || null
}

/**
 * Returns true only if the user may enter this phase.
 *
 * Fail-closed: if gates are not yet loaded, only Phase 1 is accessible.
 * This prevents Phase 4 from opening while the frontend is still loading.
 */
export function isPhaseAccessible(phaseGates, phaseId, gatesLoaded = true) {
  if (phaseId === 'founder_readiness_check' || phaseId === 'self_discovery') return true

  if (!gatesLoaded) return false

  const gate = getPhaseGate(phaseGates, phaseId)
  if (!gate) return false

  if (gate.locked === true) return false
  if (gate.status === 'BLOCKED') return false

  return true
}

/**
 * Returns rich lock information for displaying lock screens.
 */
export function getPhaseLockInfo(phaseGates, phaseId) {
  const gate = getPhaseGate(phaseGates, phaseId)
  const gatesLoaded = Boolean(Object.keys(phaseGates || {}).length)
  const index = PHASE_ORDER.indexOf(phaseId)
  const previousPhaseId = index > 0 ? PHASE_ORDER[index - 1] : null

  return {
    phaseId,
    locked: !isPhaseAccessible(phaseGates, phaseId, gatesLoaded),
    status: gate?.status || 'UNKNOWN',
    lockReason:
      gate?.lock_reason ||
      gate?.unlock_conditions?.[0] ||
      (previousPhaseId
        ? 'Complete the previous phase to unlock this phase.'
        : 'This phase is not available yet.'),
    unlockConditions: gate?.unlock_conditions || [],
    previousPhaseId,
    validationMissing: gate?.validation_missing || [],
  }
}

/**
 * Returns the first phase ID that is accessible.
 * Always returns at least 'self_discovery'.
 */
export function firstAccessiblePhaseId(phaseGates) {
  for (const phaseId of PHASE_ORDER) {
    if (isPhaseAccessible(phaseGates, phaseId, true)) return phaseId
  }
  return 'self_discovery'
}

/**
 * Returns the most relevant phase to work on next:
 * - first accessible phase that is not yet VALIDATED_COMPLETE.
 */
export function nearestAllowedPhaseId(phaseGates) {
  for (const phaseId of PHASE_ORDER) {
    const gate = phaseGates?.[phaseId]
    if (
      isPhaseAccessible(phaseGates, phaseId, true) &&
      gate?.status !== 'VALIDATED_COMPLETE'
    ) {
      return phaseId
    }
  }
  return firstAccessiblePhaseId(phaseGates)
}

/**
 * Map from phase number (1-7) to phase ID.
 */
export const PHASE_NUMBER_TO_ID = Object.fromEntries(
  PHASE_ORDER.map((id, i) => [i + 1, id])
)
