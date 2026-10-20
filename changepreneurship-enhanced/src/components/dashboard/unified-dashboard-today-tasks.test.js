import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const dashboard = readFileSync(new URL('./UnifiedDashboard.jsx', import.meta.url), 'utf8')
const pendingActionsWidget = readFileSync(new URL('./PendingActionsWidget.jsx', import.meta.url), 'utf8')

test('dashboard task card is derived from canonical venture state and pending action data', () => {
  assert.match(dashboard, /TodayTasksCard/)
  assert.match(dashboard, /nextAction: ventureState\?\.journey_stage === 'POST_JOURNEY' \? null : nextAction/)
  assert.match(dashboard, /blockers: Array\.isArray\(blockers\) \? blockers : \[\]/)
  assert.match(dashboard, /pendingActions,/)
  assert.match(dashboard, /onPendingActionsChange=\{handlePendingActionsChange\}/)
})

test('pending actions update the task summary after load and explicit approval or rejection', () => {
  assert.match(pendingActionsWidget, /onPendingActionsChange\?\.\(list\)/)
  assert.equal((pendingActionsWidget.match(/onPendingActionsChange\?\.\(remaining\)/g) || []).length, 2)
})
