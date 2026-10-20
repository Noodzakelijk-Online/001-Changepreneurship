import assert from 'node:assert/strict'
import test from 'node:test'
import {
  COMMITMENT_DISCLOSURE_VERSION,
  COMMITMENT_TYPES,
  commitmentTypeForAction,
} from './commitmentGate.js'

test('all canonical high-consequence action types are recognized', () => {
  assert.deepEqual(COMMITMENT_TYPES, [
    'QUIT_JOB',
    'INCORPORATE',
    'TAKE_LOAN',
    'SIGN_LEASE',
    'ACCEPT_INVESTMENT',
    'HIRE_DEVELOPER',
    'BUY_INVENTORY',
    'PAID_ADS',
    'PUBLIC_LAUNCH',
    'SEND_INVESTOR_MATERIALS',
  ])
  for (const commitment_type of COMMITMENT_TYPES) {
    assert.equal(commitmentTypeForAction({ action_type: commitment_type }), commitment_type)
  }
})

test('generic high-impact actions can carry a validated commitment type', () => {
  assert.equal(
    commitmentTypeForAction({
      action_type: 'HIGH_IMPACT_ACTION',
      action_data: { commitment_type: 'take_loan' },
    }),
    'TAKE_LOAN',
  )
  assert.equal(commitmentTypeForAction({ action_type: 'HIGH_IMPACT_ACTION' }), null)
  assert.equal(
    commitmentTypeForAction({ action_type: 'HIGH_IMPACT_ACTION', action_data: { commitment_type: 'SEND_EMAIL' } }),
    null,
  )
})

test('confirmation disclosure version is stable and available to API callers', () => {
  assert.equal(COMMITMENT_DISCLOSURE_VERSION, 'commitment-confirmation-v1')
})
