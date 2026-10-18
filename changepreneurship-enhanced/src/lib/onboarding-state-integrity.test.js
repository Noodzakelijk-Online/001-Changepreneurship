import assert from 'node:assert/strict'
import test from 'node:test'
import {
  loadOnboardingStatus,
  ONBOARDING_STATUS,
  onboardingStatusFromResult,
  VENTURE_PROGRESS_STATUS,
  ventureProgressStatusFromResult,
} from './onboardingState.js'

test('onboarding state distinguishes incomplete setup from an unavailable authority', () => {
  assert.equal(
    onboardingStatusFromResult({ success: true, data: { completed: true } }),
    ONBOARDING_STATUS.COMPLETE,
  )
  assert.equal(
    onboardingStatusFromResult({ success: true, data: { completed: false } }),
    ONBOARDING_STATUS.INCOMPLETE,
  )
  assert.equal(
    onboardingStatusFromResult({ success: false, status: 503 }),
    ONBOARDING_STATUS.UNKNOWN,
  )
})

test('onboarding state fails closed without classifying an outage as first-run setup', async () => {
  let endpoint
  assert.equal(
    await loadOnboardingStatus(async value => {
      endpoint = value
      return { success: false, error: 'offline' }
    }),
    ONBOARDING_STATUS.UNKNOWN,
  )
  assert.equal(endpoint, '/v1/onboarding/state')
  assert.equal(
    await loadOnboardingStatus(async () => { throw new Error('offline') }),
    ONBOARDING_STATUS.UNKNOWN,
  )
})

test('legacy progress is authoritative and a venture-state outage stays retryable', async () => {
  assert.equal(
    ventureProgressStatusFromResult({
      success: true,
      data: {
        phase_gates: {
          self_discovery: { status: 'IN_PROGRESS' },
          idea_discovery: { status: 'NOT_STARTED' },
        },
      },
    }),
    VENTURE_PROGRESS_STATUS.EXISTS,
  )
  assert.equal(
    ventureProgressStatusFromResult({
      success: true,
      data: {
        phase_gates: {
          self_discovery: { status: 'NOT_STARTED' },
          idea_discovery: { status: 'NOT_STARTED' },
        },
      },
    }),
    VENTURE_PROGRESS_STATUS.NONE,
  )
  assert.equal(
    ventureProgressStatusFromResult({ success: false, status: 503 }),
    VENTURE_PROGRESS_STATUS.UNKNOWN,
  )

  const result = await loadOnboardingStatus(async endpoint => (
    endpoint === '/v1/onboarding/state'
      ? { success: true, data: { completed: false } }
      : { success: false, status: 503, error: 'temporarily unavailable' }
  ))
  assert.equal(result, ONBOARDING_STATUS.UNKNOWN)
})

test('legacy users with phase progress skip destructive re-onboarding', async () => {
  const endpoints = []
  const result = await loadOnboardingStatus(async endpoint => {
    endpoints.push(endpoint)
    if (endpoint === '/v1/onboarding/state') {
      return { success: true, data: { completed: false } }
    }
    return {
      success: true,
      data: {
        phase_gates: {
          self_discovery: { status: 'VALIDATED_COMPLETE' },
          idea_discovery: { status: 'NOT_STARTED' },
        },
      },
    }
  })

  assert.equal(result, ONBOARDING_STATUS.COMPLETE)
  assert.deepEqual(endpoints, ['/v1/onboarding/state', '/v1/venture/state'])
})

test('sequential locks are not evidence that a new founder already completed intake', () => {
  const phase_gates = {
    self_discovery: { status: 'NOT_STARTED', assessment_id: null },
    idea_discovery: { status: 'BLOCKED', assessment_id: null },
  }
  assert.equal(ventureProgressStatusFromResult({ success: true, data: { phase_gates } }), VENTURE_PROGRESS_STATUS.NONE)
  phase_gates.idea_discovery.assessment_id = 42
  assert.equal(ventureProgressStatusFromResult({ success: true, data: { phase_gates } }), VENTURE_PROGRESS_STATUS.EXISTS)
})

test('onboarding state fails closed when a successful response is malformed', () => {
  assert.equal(ventureProgressStatusFromResult({ success: true, data: { phase_gates: { self_discovery: { status: 'UNRECOGNIZED' } } } }), VENTURE_PROGRESS_STATUS.UNKNOWN)
  assert.equal(
    onboardingStatusFromResult({ success: true, data: {} }),
    ONBOARDING_STATUS.UNKNOWN,
  )
  assert.equal(
    onboardingStatusFromResult({ success: true, data: { completed: 'false' } }),
    ONBOARDING_STATUS.UNKNOWN,
  )
  assert.equal(
    ventureProgressStatusFromResult({ success: true, data: { phase_gates: {} } }),
    VENTURE_PROGRESS_STATUS.UNKNOWN,
  )
})
