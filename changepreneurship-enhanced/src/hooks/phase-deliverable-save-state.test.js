import assert from 'node:assert/strict'
import test from 'node:test'

import { mergePhaseSaveStates } from './phaseDeliverableSaveState.js'

test('phase save state never reports saved while either persistence channel is pending or failed', () => {
  assert.deepEqual(
    mergePhaseSaveStates({ status: 'saved' }, { status: 'saving' }),
    { status: 'saving' },
  )
  assert.equal(
    mergePhaseSaveStates(
      { status: 'saved' },
      { status: 'error', error: 'dedicated save failed' },
    ).status,
    'error',
  )
  assert.deepEqual(
    mergePhaseSaveStates({ status: 'saved' }, { status: 'saved' }),
    { status: 'saved' },
  )
})
